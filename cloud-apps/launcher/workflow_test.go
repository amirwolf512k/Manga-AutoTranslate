package main

import (
	"context"
	"encoding/base64"
	"os"
	"strings"
	"testing"
)

func fakeCLI(t *testing.T, script string) *account {
	t.Helper()
	old := cli
	t.Cleanup(func() { cli = old })
	cli = t.TempDir() + "/gh"
	if err := os.WriteFile(cli, []byte("#!/bin/sh\nset -eu\necho \"$*\" >> requests\n"+script), 0700); err != nil {
		t.Fatal(err)
	}
	return &account{dir: t.TempDir()}
}

func requests(t *testing.T, a *account) string {
	t.Helper()
	b, err := os.ReadFile(a.dir + "/requests")
	if err != nil {
		t.Fatal(err)
	}
	return string(b)
}

func TestEnablePersonalFork(t *testing.T) {
	a := fakeCLI(t, `case "$*" in
   "api repos/me/Manga-AutoTranslate/actions/permissions") echo '{"enabled":false}' ;;
   "api -X PUT repos/me/Manga-AutoTranslate/actions/permissions -F enabled=true") touch enabled ;;
   "api repos/me/Manga-AutoTranslate/actions/workflows/manga-web.yml") test -f enabled; echo '{"state":"active"}' ;;
   *) exit 2 ;;
 esac`)
	if err := a.prepareActions(context.Background(), "repos/me/"+project, true); err != nil {
		t.Fatal(err)
	}
	if strings.Count(requests(t, a), "enabled=true") != 1 {
		t.Fatal("unexpected permission change")
	}
}
func TestWorkflowRegistrationAfter404(t *testing.T) {
	a := fakeCLI(t, `case "$*" in
   *actions/permissions) echo '{"enabled":true}' ;;
   *actions/workflows/manga-web.yml) if [ -e registered ];then echo '{"state":"active"}';else echo 'HTTP 404' >&2;exit 1;fi ;;
   *actions/permissions*enabled=true) touch registered ;;
   *) exit 2 ;;
 esac`)
	if err := a.prepareActions(context.Background(), "repos/me/"+project, true); err != nil {
		t.Fatal(err)
	}
}
func TestRespectPermissions(t *testing.T) {
	for _, test := range []struct {
		response string
		personal bool
	}{
		{`echo '{"enabled":false}'`, false},
		{`echo 'HTTP 403' >&2;exit 1`, true},
		{`case "$*" in *actions/permissions) echo '{"enabled":true}';; *) echo '{"state":"disabled_manually"}';; esac`, true},
	} {
		a := fakeCLI(t, test.response)
		if err := a.prepareActions(context.Background(), "repos/me/"+project, test.personal); err == nil {
			t.Fatal("expected blocked")
		}
		if strings.Contains(requests(t, a), " -X ") {
			t.Fatal("must not change explicit policy")
		}
	}
}
func TestLegacyWorkflow(t *testing.T) {
	a := fakeCLI(t, `case "$*" in
   "api repos/me/Manga-AutoTranslate/contents/"*) echo '{"sha":"c213883c0894f282ef93fc47f233a52e50be995b"}' ;;
   *"POST repos/me/Manga-AutoTranslate/git/refs"*) ;;
   *"PUT repos/me/Manga-AutoTranslate/contents/"*) echo '{"commit":{"sha":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}}' ;;
   *"dispatches"*) ;;
   *"git/ref/heads/"*) echo '{"object":{"sha":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}}' ;;
   *"DELETE repos/me/Manga-AutoTranslate/git/refs/heads/manga-cloud-"*) ;;
   *) exit 2 ;;
 esac`)
	repo := "repos/me/" + project
	ctx := context.Background()
	id := nonce()
	sha := strings.Repeat("a", 40)
	if legacy, err := a.workflowSource(ctx, repo, sha); err != nil || !legacy {
		t.Fatal("old workflow not recognized", err)
	}
	ref, err := a.previewRef(ctx, repo, sha, id, "public")
	if err != nil || ref.SHA != strings.Repeat("b", 40) {
		t.Fatal(err)
	}
	if err = a.dispatch(ctx, repo, ref, id, "public"); err != nil {
		t.Fatal(err)
	}
	a.cleanupRef(repo, ref)
	calls := requests(t, a)
	if !strings.Contains(calls, "dispatches -f ref=manga-cloud-"+id+" -f inputs[web_minutes]=120\n") || strings.Contains(calls, "branch=main") || !strings.Contains(calls, "-X DELETE") {
		t.Fatal("wrong ref or inputs")
	}
	_, encoded, _ := strings.Cut(calls, "content=")
	encoded, _, _ = strings.Cut(encoded, "\n")
	b, err := base64.StdEncoding.DecodeString(encoded)
	if err != nil || !strings.Contains(string(b), "run-name: Manga Web "+id) || !strings.Contains(string(b), "manga-"+id) || strings.Contains(string(b), "__PUBLIC_KEY__") {
		t.Fatal("template mismatch")
	}
}
func TestCurrentWorkflow(t *testing.T) {
	raw := base64.StdEncoding.EncodeToString([]byte("cloud_session:\ncloud_pub:\n"))
	a := fakeCLI(t, "echo '{\"content\":\""+raw+"\"}'")
	repo := "repos/me/" + project
	ctx := context.Background()
	if old, err := a.workflowSource(ctx, repo, "rev"); err != nil || old {
		t.Fatal(err)
	}
	if err := a.dispatch(ctx, repo, dispatchRef{"main", "rev"}, "id", "pub"); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(requests(t, a), "ref=main -f inputs[web_minutes]=120 -f inputs[cloud_session]=id -f inputs[cloud_pub]=pub") {
		t.Fatal("new schema")
	}
}
func TestKeepChangedBranch(t *testing.T) {
	a := fakeCLI(t, `echo '{"object":{"sha":"changed"}}'`)
	a.cleanupRef("repos/me/"+project, dispatchRef{"manga-cloud-" + nonce(), strings.Repeat("c", 40)})
	if strings.Contains(requests(t, a), "DELETE") {
		t.Fatal("user changes must be preserved")
	}
}

func TestOnlyEnableWebOnDisabledFork(t *testing.T) {
	a := fakeCLI(t, `case "$*" in
   *actions/permissions) echo '{"enabled":true}' ;;
   *actions/workflows/manga-web.yml)
      if [ -e registered ];then echo '{"state":"active"}';else echo '{"state":"disabled_fork"}';fi ;;
   *actions/workflows/manga-web.yml/enable) touch registered ;;
   *) exit 2 ;;
 esac`)
	if err := a.prepareActions(context.Background(), "repos/me/"+project, true); err != nil {
		t.Fatal(err)
	}
	if strings.Contains(requests(t, a), "enabled=true") {
		t.Fatal("already enabled")
	}
}
