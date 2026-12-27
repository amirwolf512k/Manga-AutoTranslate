package main

import (
	"context"
	_ "embed"
	"encoding/base64"
	"errors"
	"fmt"
	"strings"
	"time"
)

// This is the blob ID of the old, minutes-only workflow, including v1.14.637.
// Never replace an unknown workflow or write to a user's default branch.
const minutesOnlyBlob = "c213883c0894f282ef93fc47f233a52e50be995b"
const workflowFile = "/contents/.github/workflows/manga-web.yml"

//go:embed legacy.yml.tmpl
var previewTemplate string

var invalidRequest = errors.New("درخواست GitHub معتبر نبود (۴۲۲)")
var actionsOff = errors.New("GitHub Actions در این مخزن غیرفعال است")

type sourceFile struct {
	SHA     string
	Content string
}

func (a *account) workflowSource(ctx context.Context, repo, sha string) (bool, error) {
	var f sourceFile
	for i := 0; i < 6; i++ {
		err := a.get(ctx, repo+workflowFile+"?ref="+sha, &f)
		if err == missing {
			if i == 5 {
				return false, errors.New("فایل manga-web.yml در نسخهٔ فعلی فورک وجود ندارد")
			}
			if err = pause(ctx, 2*time.Second); err != nil {
				return false, err
			}
			continue
		}
		if err != nil {
			return false, err
		}
		break
	}
	if f.SHA == minutesOnlyBlob {
		return true, nil
	}
	raw, err := base64.StdEncoding.DecodeString(f.Content)
	if err != nil || !strings.Contains(string(raw), "cloud_session:") || !strings.Contains(string(raw), "cloud_pub:") {
		return false, errors.New("نسخهٔ گردش‌کار وب این فورک با Cloud سازگار نیست")
	}
	return false, nil
}

// Only invoked by Start, after syncFork verifies ownership, origin and revision.
// Login remains read-only. Do not change allowed_actions or token permissions.
func (a *account) prepareActions(ctx context.Context, repo string, personal bool) error {
	err := a.check(ctx, repo)
	if err != nil && (!personal || (err != actionsOff && err != missing)) {
		return err
	}
	enabledHere := false
	for i := 0; i < 16; i++ {
		if i > 0 {
			if err = pause(ctx, 3*time.Second); err != nil {
				return err
			}
		}
		var wf struct{ State string }
		if err == nil || enabledHere {
			err = a.get(ctx, repo+workflow, &wf)
			if err == nil {
				switch wf.State {
				case "active":
					return nil
				case "disabled_fork":
					if !personal {
						return actionsOff
					}
					a.say("فعال‌سازی گردش‌کار وب")
					err = a.call(ctx, nil, "api", "-X", "PUT", repo+workflow+"/enable")
					if err != nil && err != missing {
						return err
					}
					continue
				default:
					return errors.New("گردش‌کار وب توسط مالک یا سیاست مخزن غیرفعال شده است")
				}
			}
			if err != missing {
				return err
			}
		}
		// GitHub may hide all workflow registrations while a new fork is disabled.
		// Don't assume that a missing registration means the YAML itself is missing.
		if personal && !enabledHere {
			a.say("فعال‌سازی GitHub Actions در فورک شخصی")
			err = a.call(ctx, nil, "api", "-X", "PUT", repo+"/actions/permissions", "-F", "enabled=true")
			if err == access {
				return errors.New("GitHub اجازهٔ فعال‌سازی Actions روی این فورک را نداد (۴۰۳)")
			}
			if err != nil && err != missing {
				return err
			}
			enabledHere = err == nil
		}
		a.say("در انتظار ثبت گردش‌کار وب در GitHub")
	}
	return errors.New("فایل وب موجود است اما GitHub هنوز گردش‌کار فورک را ثبت نکرده است")
}

type dispatchRef struct{ Branch, SHA string }

func (a *account) cleanupRef(repo string, r dispatchRef) {
	if !strings.HasPrefix(r.Branch, "manga-cloud-") || len(r.SHA) != 40 {
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	var found struct{ Object struct{ SHA string } }
	if err := a.get(ctx, repo+"/git/ref/heads/"+r.Branch, &found); err == nil && found.Object.SHA == r.SHA {
		_ = a.call(ctx, nil, "api", "-X", "DELETE", repo+"/git/refs/heads/"+r.Branch)
	}
}

func (a *account) previewRef(ctx context.Context, repo, sha, id, pub string) (dispatchRef, error) {
	r := dispatchRef{"manga-cloud-" + id, sha}
	if strings.EqualFold(repo, "repos/"+upstream) {
		return dispatchRef{}, access
	}
	a.say("آماده‌سازی شاخهٔ موقت برای نسخهٔ قدیمی وب")
	if err := a.call(ctx, nil, "api", "-X", "POST", repo+"/git/refs", "-f", "ref=refs/heads/"+r.Branch, "-f", "sha="+sha); err != nil {
		return dispatchRef{}, fmt.Errorf("ساخت شاخهٔ موقت انجام نشد. %w", err)
	}
	// Only public material is used in the workflow. The private key never leaves
	// the device. Both the old and new dispatch schemas accept web_minutes.
	text := strings.NewReplacer("__SESSION__", id, "__PUBLIC_KEY__", pub).Replace(previewTemplate)
	var result struct{ Commit struct{ SHA string } }
	err := a.call(ctx, &result, "api", "-X", "PUT", repo+workflowFile,
		"-f", "branch="+r.Branch, "-f", "sha="+minutesOnlyBlob,
		"-f", "message=Prepare temporary Manga Cloud preview",
		"-f", "content="+base64.StdEncoding.EncodeToString([]byte(text)))
	if err != nil || len(result.Commit.SHA) != 40 {
		a.cleanupRef(repo, r)
		if err == nil {
			err = missing
		}
		return dispatchRef{}, fmt.Errorf("ساخت گردش‌کار موقت ممکن نشد. %w", err)
	}
	r.SHA = result.Commit.SHA
	return r, nil
}

func (a *account) dispatch(ctx context.Context, repo string, r dispatchRef, id, pub string) error {
	args := []string{"api", "-X", "POST", repo + workflow + "/dispatches", "-f", "ref=" + r.Branch, "-f", "inputs[web_minutes]=120"}
	if r.Branch == "main" {
		args = append(args, "-f", "inputs[cloud_session]="+id, "-f", "inputs[cloud_pub]="+pub)
	}
	for i := 0; i < 5; i++ {
		err := a.call(ctx, nil, args...)
		if err == nil {
			return nil
		}
		// A new ref can be briefly invisible to Actions. Only retry explicit
		// rejections, never a network timeout after a potentially accepted POST.
		if err != missing && err != invalidRequest {
			return err
		}
		if i == 4 {
			return fmt.Errorf("GitHub اجرای وب را روی شاخهٔ انتخاب‌شده نپذیرفت. %w", err)
		}
		if err = pause(ctx, 2*time.Second); err != nil {
			return err
		}
	}
	return missing
}
