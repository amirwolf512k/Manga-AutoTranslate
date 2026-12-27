package main

import (
	"bufio"
	"context"
	"crypto/rand"
	"crypto/rsa"
	"crypto/sha256"
	"crypto/x509"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"time"
)

const project = "Manga-AutoTranslate"
const upstream = "amirwolf5122/" + project
const workflow = "/actions/workflows/manga-web.yml"

var deviceCode = regexp.MustCompile("one-time code: ([A-Z0-9]{4}-[A-Z0-9]{4})")
var origin = regexp.MustCompile("^https://[a-zA-Z0-9-]+[.]gradio[.]live$")
var username = regexp.MustCompile("^[A-Za-z0-9-]{1,39}$")
var missing = errors.New("مخزن یا گردش‌کار وب پیدا نشد")
var access = errors.New("GitHub اجازهٔ این عملیات را نداد. وضعیت Actions و مجوز حساب را بررسی کنید")
var offline = errors.New("ارتباط با GitHub برقرار نشد")
var conflict = errors.New("فورک تغییرات مستقل دارد. برای حفظ تغییرات شما اجرا متوقف شد")

func nonce() string { b := make([]byte, 16); rand.Read(b); return hex.EncodeToString(b) }

func (a *account) command(ctx context.Context, args ...string) *exec.Cmd {
	cmd := exec.CommandContext(ctx, cli, args...)
	cmd.Dir = a.dir
	for _, s := range os.Environ() {
		key, _, _ := strings.Cut(s, "=")
		k := strings.ToUpper(key)
		if strings.HasPrefix(k, "GH_") || strings.HasPrefix(k, "GITHUB_") || strings.HasPrefix(k, "GIT_") || k == "NO_COLOR" {
			continue
		}
		cmd.Env = append(cmd.Env, s)
	}
	cmd.Env = append(cmd.Env, "GH_CONFIG_DIR="+a.dir, "GH_PROMPT_DISABLED=1", "GH_NO_UPDATE_NOTIFIER=1", "NO_COLOR=1", "GH_NO_EXTENSION_UPDATE_NOTIFIER=1")
	return cmd
}

func (a *account) call(ctx context.Context, out any, args ...string) error {
	ctx, done := context.WithTimeout(ctx, 45*time.Second)
	defer done()
	data, err := a.command(ctx, args...).Output()
	if err != nil {
		var ex *exec.ExitError
		if errors.As(err, &ex) {
			msg := string(ex.Stderr)
			switch {
			case strings.Contains(msg, "HTTP 404"):
				return missing
			case strings.Contains(msg, "HTTP 403"), strings.Contains(msg, "HTTP 429"):
				return access
			case strings.Contains(msg, "HTTP 409"):
				return conflict
			case strings.Contains(msg, "HTTP 422"):
				return errors.New("GitHub درخواست را نپذیرفت. نسخهٔ گردش‌کار و تنظیمات فورک را بررسی کنید")
			case strings.Contains(msg, "HTTP 401"), strings.Contains(msg, "gh auth login"):
				return errors.New("ورود به GitHub را تکرار کنید")
			}
		}
		return offline
	}
	if out != nil && json.Unmarshal(data, out) != nil {
		return errors.New("پاسخ GitHub معتبر نبود")
	}
	return nil
}
func (a *account) get(ctx context.Context, path string, out any) error {
	return a.call(ctx, out, "api", path)
}
func (a *account) user(ctx context.Context) (string, error) {
	var u struct{ Login string }
	if err := a.get(ctx, "user", &u); err != nil {
		return "", err
	}
	if !username.MatchString(u.Login) {
		return "", access
	}
	return u.Login, nil
}
func (a *account) login(ctx context.Context) error {
	cmd := a.command(ctx, "auth", "login", "--web", "--hostname", "github.com", "--git-protocol", "https", "--skip-ssh-key", "--scopes", "workflow")
	r, err := cmd.StderrPipe()
	if err != nil {
		return offline
	}
	cmd.Stdout = cmd.Stderr
	if cmd.Start() != nil {
		return errors.New("GitHub CLI اجرا نشد")
	}
	scan := bufio.NewScanner(r)
	for scan.Scan() {
		if m := deviceCode.FindStringSubmatch(scan.Text()); m != nil {
			a.update(func(s *state) { s.Code = m[1]; s.Message = "در انتظار تأیید GitHub" })
		}
	}
	if cmd.Wait() != nil {
		return errors.New("ورود کامل نشد یا کد منقضی شد")
	}
	name, err := a.user(ctx)
	if err != nil {
		return err
	}
	a.update(func(s *state) { s.Name = name; s.Code = ""; s.Message = "بررسی دسترسی به Actions" })
	repo := "repos/" + name + "/" + project
	if err = a.check(ctx, repo); err == missing {
		err = nil
	}
	if err == nil {
		a.say("آمادهٔ شروع")
	}
	return err
}
func (a *account) check(ctx context.Context, repo string) error {
	var p struct{ Enabled bool }
	if err := a.get(ctx, repo+"/actions/permissions", &p); err != nil {
		return err
	}
	if !p.Enabled {
		return errors.New("GitHub Actions در این مخزن غیرفعال است")
	}
	return nil
}
func pause(ctx context.Context, d time.Duration) error {
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-time.After(d):
		return nil
	}
}

type repository struct {
	FullName string `json:"full_name"`
	Parent   struct {
		FullName string `json:"full_name"`
	}
}

func (a *account) syncFork(ctx context.Context, owner string) (string, error) {
	repo := "repos/" + owner + "/" + project
	var base, head struct{ Sha string }
	if err := a.get(ctx, "repos/"+upstream+"/commits/main", &base); err != nil {
		return "", err
	}
	if len(base.Sha) != 40 {
		return "", missing
	}
	if strings.EqualFold(owner+"/"+project, upstream) {
		return base.Sha, nil
	}
	var fork repository
	err := a.get(ctx, repo, &fork)
	if err == missing {
		a.say("ساخت فورک شخصی")
		if err = a.call(ctx, nil, "api", "-X", "POST", "repos/"+upstream+"/forks", "-F", "default_branch_only=true"); err != nil {
			return "", err
		}
		for i := 0; i < 20; i++ {
			if err = pause(ctx, 3*time.Second); err != nil {
				return "", err
			}
			err = a.get(ctx, repo, &fork)
			if err != missing && fork.Parent.FullName != "" {
				break
			}
		}
	}
	if err != nil {
		return "", err
	}
	if !strings.EqualFold(fork.FullName, owner+"/"+project) || !strings.EqualFold(fork.Parent.FullName, upstream) {
		return "", errors.New("مخزن هم‌نام فورک این پروژه نیست")
	}
	if err = a.get(ctx, repo+"/commits/main", &head); err != nil {
		return "", err
	}
	if head.Sha == base.Sha {
		return head.Sha, nil
	}
	var comp struct{ Status string }
	if err = a.get(ctx, repo+"/compare/"+head.Sha+"..."+base.Sha, &comp); err != nil {
		return "", err
	}
	if comp.Status != "ahead" {
		return "", conflict
	}
	a.say("به‌روزرسانی فورک")
	if err = a.call(ctx, nil, "api", "-X", "POST", repo+"/merge-upstream", "-f", "branch=main"); err != nil {
		return "", err
	}
	if err = a.get(ctx, repo+"/commits/main", &head); err != nil {
		return "", err
	}
	if base.Sha != head.Sha {
		return "", conflict
	}
	return head.Sha, nil
}

type run struct {
	ID     int64
	Title  string `json:"display_title"`
	SHA    string `json:"head_sha"`
	Status string
}
type endpoint struct {
	URL     string
	Expires int64
	Proof   string
}

func decodeEndpoint(key *rsa.PrivateKey, encrypted []byte) (endpoint, error) {
	raw, err := rsa.DecryptOAEP(sha256.New(), rand.Reader, key, encrypted, nil)
	var e endpoint
	now := time.Now().Unix()
	if err != nil || json.Unmarshal(raw, &e) != nil || !origin.MatchString(e.URL) || e.Expires <= now || e.Expires > now+7500 || len(e.Proof) != 32 {
		return endpoint{}, errors.New("نشانی یا زمان نشست معتبر نیست")
	}
	return e, nil
}

func (a *account) start(ctx context.Context) error {
	name, err := a.user(ctx)
	if err != nil {
		return err
	}
	if a.view().Name != name {
		return access
	}
	owner := name + "/" + project
	repo := "repos/" + owner
	a.say("بررسی فورک")
	sha, err := a.syncFork(ctx, name)
	if err != nil {
		return err
	}
	if err = a.check(ctx, repo); err != nil {
		return err
	}
	wf := repo + workflow
	var w struct{ State string }
	if err = a.get(ctx, wf, &w); err != nil {
		return err
	}
	if w.State == "disabled_fork" {
		if err = a.call(ctx, nil, "api", "-X", "PUT", wf+"/enable"); err != nil {
			return err
		}
	} else if w.State != "active" {
		return access
	}
	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		return err
	}
	pub, _ := x509.MarshalPKIXPublicKey(&key.PublicKey)
	id := nonce()
	a.say("در صف GitHub Actions")
	if err = a.call(ctx, nil, "api", "-X", "POST", wf+"/dispatches", "-f", "ref=main", "-f", "inputs[web_minutes]=120", "-f", "inputs[cloud_session]="+id, "-f", "inputs[cloud_pub]="+base64.StdEncoding.EncodeToString(pub)); err != nil {
		return err
	}
	var job run
	for job.ID == 0 {
		if err = pause(ctx, 4*time.Second); err != nil {
			return err
		}
		var list struct {
			Runs []run `json:"workflow_runs"`
		}
		if err = a.get(ctx, wf+"/runs?event=workflow_dispatch&per_page=30", &list); err == offline {
			continue
		} else if err != nil {
			return err
		}
		for _, j := range list.Runs {
			if j.Title == "Manga Web "+id && j.SHA == sha {
				job = j
				break
			}
		}
	}
	a.update(func(s *state) { s.Run = job.ID; s.Message = "راه‌اندازی وب" })
	rid := strconv.FormatInt(job.ID, 10)
	path := repo + "/actions/runs/" + rid
	for {
		if err = pause(ctx, 7*time.Second); err != nil {
			return err
		}
		if err = a.get(ctx, path, &job); err == offline {
			continue
		} else if err != nil {
			return err
		}
		if job.Status == "completed" {
			return fmt.Errorf("اجرای شمارهٔ %d پیش از آماده شدن وب پایان یافت", job.ID)
		}
		var items struct{ Artifacts []struct{ Name string } }
		if err = a.get(ctx, path+"/artifacts", &items); err == offline {
			continue
		} else if err != nil {
			return err
		}
		for _, it := range items.Artifacts {
			if it.Name != "manga-"+id {
				continue
			}
			dir, err := os.MkdirTemp(a.dir, "address-")
			if err != nil {
				return err
			}
			defer os.RemoveAll(dir)
			if err = a.call(ctx, nil, "run", "download", rid, "--repo", owner, "--name", it.Name, "--dir", dir); err != nil {
				continue
			}
			encrypted, err := os.ReadFile(filepath.Join(dir, "endpoint.bin"))
			if err != nil {
				return missing
			}
			e, err := decodeEndpoint(key, encrypted)
			if err != nil {
				return err
			}
			a.update(func(s *state) { s.Endpoint = e; s.Message = "وب آماده است" })
			return nil
		}
	}
}
