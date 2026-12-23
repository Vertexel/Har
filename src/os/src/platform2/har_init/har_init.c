/*
 * har_init.c - Minimal PID 1 init shim for Har OS
 * Mounts virtual filesystems, initializes Debian rootfs overlay,
 * starts har_memd (C), har_core (Haskell), and HarManager (C# AOT).
 */

#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

typedef struct {
    const char *name;
    const char *binary;
    const char *const argv[4];
} har_service_t;

static const har_service_t CORE_SERVICES[] = {
    { "har_memd",       "/usr/libexec/har/har_memd",       { "har_memd", "--policy=high-mem", NULL } },
    { "har_core",       "/usr/libexec/har/har_core",       { "har_core", "--budget-mb=200", NULL } },
    { "har_manager",    "/usr/libexec/har/HarManager",     { "HarManager", "--debian-bridge", NULL } },
    { "har_compositor", "/usr/libexec/har/har_compositor", { "har_compositor", "--theme=m3-orange", NULL } },
};

static int mount_virtfs(const char *src, const char *target, const char *fstype, unsigned long flags) {
    mkdir(target, 0755);
    if (mount(src, target, fstype, flags, NULL) != 0 && errno != EBUSY) {
        fprintf(stderr, "[har_init] mount %s -> %s failed: %s\n", src, target, strerror(errno));
        return -1;
    }
    return 0;
}

static pid_t spawn_service(const har_service_t *svc) {
    pid_t pid = fork();
    if (pid == 0) {
        execv(svc->binary, (char *const *)svc->argv);
        fprintf(stderr, "[har_init] exec %s failed: %s\n", svc->binary, strerror(errno));
        _exit(127);
    }
    fprintf(stdout, "[har_init] started %-14s pid=%d\n", svc->name, (int)pid);
    return pid;
}

int main(void) {
    printf("Har OS 1.0 (Debian Bookworm + Har Manager) booting...\n");

    mount_virtfs("proc",     "/proc",    "proc",     MS_NOSUID | MS_NOEXEC | MS_NODEV);
    mount_virtfs("sysfs",    "/sys",     "sysfs",    MS_NOSUID | MS_NOEXEC | MS_NODEV);
    mount_virtfs("devtmpfs", "/dev",     "devtmpfs", MS_NOSUID);
    mount_virtfs("tmpfs",    "/run",     "tmpfs",    MS_NOSUID | MS_NODEV);
    mount_virtfs("cgroup2",  "/sys/fs/cgroup", "cgroup2", MS_NOSUID | MS_NOEXEC | MS_NODEV);

    size_t count = sizeof(CORE_SERVICES) / sizeof(CORE_SERVICES[0]);
    for (size_t i = 0; i < count; ++i) {
        spawn_service(&CORE_SERVICES[i]);
    }

    int status = 0;
    while (1) {
        pid_t reaped = waitpid(-1, &status, 0);
        if (reaped < 0 && errno == EINTR) {
            continue;
        }
        if (reaped < 0) {
            break;
        }
    }
    return 0;
}
