#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>

#include "launcher_b64.h"

int main(int argc, char **argv) {
    char dir[MAX_PATH + 4];
    DWORD n = GetModuleFileNameA(NULL, dir, MAX_PATH);
    if (n > 0 && n < MAX_PATH) {
        char *slash = strrchr(dir, '\\');
        if (slash) *slash = '\0';
        if (!SetEnvironmentVariableA("MANGA_EXE_DIR", dir)) {
            fprintf(stderr, "[!] SetEnvironmentVariable failed\n");
        }
    }

    size_t need = strlen(PS_B64) + 128;
    char *cmd = (char *)malloc(need);
    if (!cmd) {
        fprintf(stderr, "[!] out of memory\n");
        return 1;
    }
    snprintf(cmd, need,
             "powershell.exe -NoProfile -ExecutionPolicy Bypass "
             "-EncodedCommand %s",
             PS_B64);

    int rc = (int)system(cmd);
    free(cmd);
    if (rc != 0) {
        printf("[i] Press Enter to close...");
        fflush(stdout);
        getchar();
    }
    return rc == 0 ? 0 : 1;
}
