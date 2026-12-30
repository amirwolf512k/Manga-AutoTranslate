package main

import (
	"context"
	_ "embed"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"
)

// This intermediate release had the session inputs but no embedded navigation.
const oldNavigationBlob = "9d2d7c4aecc135743146b709e789f675bd50e1a2"

// Older releases including v1.14.637 only accepted web_minutes.
const minutesOnlyBlob = "c213883c0894f282ef93fc47f233a52e50be995b"
const workflowFile = "/contents/.github/workflows/manga-web.yml"

//go:embed legacy.yml.tmpl
var previewTemplate string

var invalidRequest = errors.New("invalidRequest")
var actionsLimited = errors.New("actionsLimited")
var rateLimited = errors.New("rateLimited")
var actionsOff = errors.New("actionsOff")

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
				return false, errors.New("noFile")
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
	if f.SHA == minutesOnlyBlob || (f.SHA == oldNavigationBlob && !strings.EqualFold(repo, "repos/"+upstream)) {
		return true, nil
	}
	raw, err := base64.StdEncoding.DecodeString(f.Content)
	if err != nil || !strings.Contains(string(raw), "cloud_session:") || !strings.Contains(string(raw), "cloud_pub:") {
		return false, errors.New("incompatible")
	}
	return false, nil
}

// Only invoked by Start, after syncFork verifies ownership, origin and revision.
// Login remains read-only. Do not change allowed_actions or token permissions.
func (a *account) prepareActions(ctx context.Context, repo string, personal bool, path string) error {
	err := a.check(ctx, repo)
	if err != nil && (!personal || (err != actionsOff && err != missing)) {
		return err
	}
	// GitHub registration is eventually consistent. Send at most one PUT
	// per setting per Start and only poll status after an accepted write.
	repoRequested, workflowRequested := false, false
	for i := 0; i < 16; i++ {
		if i > 0 {
			if err = pause(ctx, 3*time.Second); err != nil {
				return err
			}
		}
		var wf struct{ State string }
		if err == nil || repoRequested || workflowRequested {
			err = a.get(ctx, repo+path, &wf)
			if err == nil {
				switch wf.State {
				case "active":
					return nil
				case "disabled_fork":
					if !personal {
						return actionsOff
					}
					if workflowRequested {
						a.say("registering")
						continue
					}
					workflowRequested = true
					a.say("enable")
					err = a.call(ctx, nil, "api", "-X", "PUT", repo+path+"/enable")
					if err == access || err == invalidRequest || err == conflict {
						return errors.New("activationFailed")
					}
					if err != nil && err != missing {
						return err
					}
					continue
				default:
					return errors.New("disabled")
				}
			}
			if err != missing {
				return err
			}
		}
		// GitHub may hide all workflow registrations while a new fork is disabled.
		// Don't assume that a missing registration means the YAML itself is missing.
		if personal && !repoRequested && !workflowRequested {
			repoRequested = true
			a.say("enableActions")
			err = a.call(ctx, nil, "api", "-X", "PUT", repo+"/actions/permissions", "-F", "enabled=true")
			if err == access || err == invalidRequest || err == conflict {
				return errors.New("activationFailed")
			}
			if err != nil && err != missing {
				return err
			}
		}
		a.say("registering")
	}
	if workflowRequested || repoRequested {
		return errors.New("activationFailed")
	}
	return errors.New("notRegistered")
}

// Add a standalone dispatch-only workflow once to a known legacy fork.
// A create omits the blob SHA so GitHub rejects overwriting existing files.
func (a *account) ensureBridge(ctx context.Context, repo, rev string) (string, error) {
	if strings.EqualFold(repo, "repos/"+upstream) {
		return "", access
	}
	body := map[string]string{"branch": "main", "message": "Set up Manga Cloud compatibility workflow", "content": base64.StdEncoding.EncodeToString([]byte(previewTemplate))}
	switch previous, err := a.checkBridge(ctx, repo, rev); err {
	case missing:
		a.say("compat")
	case upgradeBridge:
		a.say("updateWorkflow")
		body["sha"] = previous
	default:
		return rev, err
	}
	var result struct{ Commit struct{ SHA string } }
	// Send workflow contents over stdin to stay below the Windows command-line limit.
	payload, err := json.Marshal(body)
	if err != nil {
		return "", err
	}
	err = a.callInput(ctx, &result, payload, "api", "-X", "PUT", repo+"/contents/"+bridgePath, "--input", "-")
	if err != nil {
		return "", fmt.Errorf("addFailed|%w", err)
	}
	if len(result.Commit.SHA) != 40 {
		return "", missing
	}
	if lag, err := a.compareFork(ctx, repo, rev, result.Commit.SHA); err != nil {
		return "", err
	} else if lag || result.Commit.SHA == rev {
		return "", conflict
	}
	return result.Commit.SHA, nil
}

func (a *account) dispatch(ctx context.Context, wf, id, pub string) error {
	args := []string{"api", "-X", "POST", wf + "/dispatches", "-f", "ref=main", "-f", "inputs[web_minutes]=60", "-f", "inputs[cloud_session]=" + id, "-f", "inputs[cloud_pub]=" + pub}
	for i := 0; i < 5; i++ {
		err := a.call(ctx, nil, args...)
		if err == nil {
			return nil
		}
		// A new workflow can be briefly invisible to Actions. Only retry explicit
		// rejections, never a network timeout after a potentially accepted POST.
		if err != missing && err != invalidRequest {
			return err
		}
		if i == 4 {
			return fmt.Errorf("runFailed|%w", err)
		}
		if err = pause(ctx, 2*time.Second); err != nil {
			return err
		}
	}
	return missing
}
