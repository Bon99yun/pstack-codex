/* Run inside bubblewrap. Bun resolves open directories via /proc/self/fd.
 * Permit readlink there without exposing mount tables or process records. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/landlock.h>
#include <stdint.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>

static int allow_path(int rules, const char *path, uint64_t rights) {
    int fd = open(path, O_PATH | O_CLOEXEC);
    if (fd < 0) return -1;
    struct landlock_path_beneath_attr rule = {.parent_fd = fd, .allowed_access = rights};
    int rc = syscall(SYS_landlock_add_rule, rules, LANDLOCK_RULE_PATH_BENEATH, &rule, 0);
    close(fd);
    return rc;
}

int main(int argc, char **argv) {
    if (argc < 2) return 125;
    const uint64_t read_tree = LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_READ_DIR;
    const uint64_t run_file = LANDLOCK_ACCESS_FS_EXECUTE | LANDLOCK_ACCESS_FS_READ_FILE;
    struct landlock_ruleset_attr policy = {.handled_access_fs = read_tree | LANDLOCK_ACCESS_FS_EXECUTE};
    int rules = syscall(SYS_landlock_create_ruleset, &policy, sizeof(policy), 0);
    if (rules < 0 || prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) return 125;
    const char *dirs[] = {".", "/tmp", "/etc", "/dev", "/lib", "/lib64"};
    for (unsigned i = 0; i < sizeof(dirs) / sizeof(*dirs); ++i)
        if (allow_path(rules, dirs[i], read_tree)) return 125;
    if (allow_path(rules, argv[1], run_file) ||
        allow_path(rules, "/lib64/ld-linux-x86-64.so.2", run_file) ||
        syscall(SYS_landlock_restrict_self, rules, 0)) return 125;
    close(rules);
    execv(argv[1], &argv[1]);
    return 126;
}
