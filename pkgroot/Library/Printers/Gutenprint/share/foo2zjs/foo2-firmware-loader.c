/*
 * On-demand USB hotplug firmware loader for host-based HP LaserJet printers (foo2zjs family).
 *
 * Launched by launchd via LaunchEvents (com.apple.iokit.matching) when a supported printer is
 * plugged in or powered on. Uploads the matching sihp*.dl firmware in its own CUPS usb backend
 * invocation so the printer can reset/re-enumerate cleanly before any print job starts.
 *
 * Everything, including the usb backend's own messages, goes to stderr, which the LaunchDaemon
 * writes to /Library/Logs/foo2-firmware-loader.log.
 *
 * License: GPL-2.0-or-later, same as foo2zjs.
 */
#include <ctype.h>
#include <dispatch/dispatch.h>
#include <errno.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <xpc/xpc.h>

#define DEFAULT_USB_BACKEND "/usr/libexec/cups/backend/usb"
#define DEFAULT_FIRMWARE_DIR "/Library/Printers/Gutenprint/share/foo2zjs/firmware/"
#define UPLOAD_TIMEOUT 60 /* seconds; a good upload takes a few, a stuck one never ends */
#define CHECK_SECONDS 10  /* between looks at a printer restarting after an upload */
#define CHECKS 3
#define PLUG_SECONDS 5    /* from the USB event to the first look at the printer */
#define MAX_UPLOADS 2
#define UPLOAD_TIMED_OUT (-2)

struct fw_entry {
    const char *model;
    const char *file;
};

static const struct fw_entry FW_MODELS[] = {
    {"HP LaserJet 1000",   "sihp1000.dl"},
    {"HP LaserJet 1005",   "sihp1005.dl"},
    {"HP LaserJet 1018",   "sihp1018.dl"},
    {"HP LaserJet 1020",   "sihp1020.dl"},
    {"HP LaserJet P1005",  "sihpP1005.dl"},
    {"HP LaserJet P1006",  "sihpP1006.dl"},
    {"HP LaserJet P1007",  "sihpP1005.dl"},
    {"HP LaserJet P1008",  "sihpP1006.dl"},
    {"HP LaserJet P1505n", "sihpP1505.dl"},
    {"HP LaserJet P1505",  "sihpP1505.dl"},
    {NULL, NULL}
};

static const char *usb_backend_path(void)
{
    if (geteuid() != 0) {
        const char *env = getenv("FOO2_USB_BACKEND");
        if (env && *env)
            return env;
    }
    return DEFAULT_USB_BACKEND;
}

static const char *firmware_dir_path(void)
{
    if (geteuid() != 0) {
        const char *env = getenv("FOO2_FIRMWARE_DIR");
        if (env && *env)
            return env;
    }
    return DEFAULT_FIRMWARE_DIR;
}

/* the overrides are for tests, and ignored for the root daemon */
static int seconds_setting(const char *name, int fallback)
{
    if (geteuid() != 0) {
        const char *env = getenv(name);
        if (env && *env)
            return atoi(env);
    }
    return fallback;
}

static void logmsg(const char *fmt, ...)
{
    char stamp[32] = "";
    time_t now = time(NULL);
    struct tm tm;
    va_list ap;

    if (localtime_r(&now, &tm))
        strftime(stamp, sizeof(stamp), "%Y-%m-%d %H:%M:%S", &tm);
    fprintf(stderr, "%s foo2-firmware-loader: ", stamp);
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
}

/* Firmware file for the model in a usb backend discovery line, or NULL if it needs none. */
static const char *match_firmware(const char *line)
{
    const char *mdl = strstr(line, "MDL:");
    const char *end;
    size_t len;

    if (!mdl)
        return NULL;
    mdl += 4;
    end = strpbrk(mdl, ";\"\r\n");
    len = end ? (size_t)(end - mdl) : strlen(mdl);
    while (len > 0 && isspace((unsigned char)mdl[len - 1]))
        len--;

    for (const struct fw_entry *e = FW_MODELS; e->model; e++) {
        if (strlen(e->model) == len && strncasecmp(mdl, e->model, len) == 0)
            return e->file;
    }
    return NULL;
}

/* 1 = reaped, 0 = still running after the given time, -1 = error */
static int wait_for(pid_t pid, int seconds, int *status)
{
    for (int tick = 0; tick <= seconds * 10; tick++) {
        pid_t r = waitpid(pid, status, WNOHANG);
        if (r == pid)
            return 1;
        if (r < 0 && errno != EINTR)
            return -1;
        usleep(100000);
    }
    return 0;
}

/* 0 = sent, -1 = failed, UPLOAD_TIMED_OUT = the printer stopped taking data */
static int upload_firmware(const char *backend, const char *uri, const char *fw_path)
{
    pid_t pid;
    int status = 0, done;

    if (access(fw_path, R_OK) != 0) {
        logmsg("can't read %s: %s", fw_path, strerror(errno));
        return -1;
    }

    pid = fork();
    if (pid < 0)
        return -1;
    if (pid == 0) {
        char *argv[] = {(char *)backend, "1", "root", "firmware", "1", "", (char *)fw_path, NULL};
        setenv("DEVICE_URI", uri, 1);
        execv(backend, argv);
        _exit(127);
    }
    done = wait_for(pid, seconds_setting("FOO2_UPLOAD_TIMEOUT", UPLOAD_TIMEOUT), &status);
    if (done == 0) {
        /* a stuck upload would block every later USB event */
        kill(pid, SIGTERM);
        if (wait_for(pid, 2, &status) == 0) {
            kill(pid, SIGKILL);
            wait_for(pid, 5, &status);
        }
        return UPLOAD_TIMED_OUT;
    }
    if (done < 0)
        return -1;
    if (WIFEXITED(status) && WEXITSTATUS(status) == 0)
        return 0;
    logmsg("usb backend ended with wait status %d", status);
    return -1;
}

/*
 * One look at the connected printers, sending firmware to those without it if upload is set.
 * Returns how many uploads ran to an end and should be checked, or -1 if we couldn't look.
 * confirmed is set if printers were listed and all of them report firmware.
 */
static int scan_and_load(int upload, int *confirmed)
{
    const char *backend = usb_backend_path();
    const char *fw_dir = firmware_dir_path();
    int p[2], sent = 0, seen = 0, running = 0, status = 0;
    pid_t pid;
    FILE *fp;
    char line[4096];

    if (pipe(p) != 0)
        return -1;
    pid = fork();
    if (pid < 0) {
        close(p[0]);
        close(p[1]);
        return -1;
    }
    if (pid == 0) {
        char *argv[] = {(char *)backend, NULL};
        dup2(p[1], STDOUT_FILENO);
        close(p[0]);
        close(p[1]);
        execv(backend, argv);
        _exit(127);
    }
    close(p[1]);

    fp = fdopen(p[0], "r");
    if (!fp) {
        close(p[0]);
        waitpid(pid, &status, 0);
        return -1;
    }

    while (fgets(line, sizeof(line), fp)) {
        const char *fw = match_firmware(line);
        char *uri_start, *uri_end, uri[1024], fw_path[1024];
        size_t uri_len;
        int result;

        if (!fw)
            continue;
        seen++;
        line[strcspn(line, "\r\n")] = 0;
        logmsg("found %s", line);
        if (strstr(line, "FWVER:")) {
            logmsg("firmware is running, nothing to send");
            running++;
            continue;
        }
        if (!upload) {
            logmsg("printer reports no firmware yet");
            continue;
        }
        uri_start = strstr(line, "usb://");
        if (!uri_start)
            continue;
        uri_end = strpbrk(uri_start, " \t\r\n");
        uri_len = uri_end ? (size_t)(uri_end - uri_start) : strlen(uri_start);
        if (uri_len == 0 || uri_len >= sizeof(uri))
            continue;
        memcpy(uri, uri_start, uri_len);
        uri[uri_len] = '\0';

        if (snprintf(fw_path, sizeof(fw_path), "%s%s", fw_dir, fw) >= (int)sizeof(fw_path))
            continue;
        logmsg("sending %s to %s", fw, uri);
        result = upload_firmware(backend, uri, fw_path);
        if (result == UPLOAD_TIMED_OUT) {
            logmsg("upload timed out and was stopped; turn the printer off and on");
            continue;
        }
        logmsg(result == 0 ? "upload finished" : "upload failed");
        sent++;
    }
    fclose(fp);
    while (waitpid(pid, &status, 0) < 0 && errno == EINTR)
        ;
    if (!seen)
        logmsg("no supported printer listed (usb backend wait status %d)", status);
    if (confirmed)
        *confirmed = seen && running == seen;
    return sent;
}

/*
 * Send, then watch the printer while it restarts. Sending again too early would be the very
 * double upload that wedges it, so that happens once, and only after it had its time.
 */
static int load_firmware(void)
{
    for (int attempt = 0; attempt < MAX_UPLOADS; attempt++) {
        int sent = scan_and_load(1, NULL);
        if (sent <= 0)
            return sent;
        for (int i = 0; i < CHECKS; i++) {
            int confirmed = 0;
            sleep(seconds_setting("FOO2_CHECK_SECONDS", CHECK_SECONDS));
            if (scan_and_load(0, &confirmed) < 0)
                return -1;
            if (confirmed)
                return 0;
        }
    }
    logmsg("giving up until the printer is plugged in or switched on again");
    return 0;
}

static dispatch_source_t idle_timer = NULL;

static void arm_exit(dispatch_queue_t q)
{
    if (idle_timer) {
        dispatch_source_cancel(idle_timer);
        dispatch_release(idle_timer);
        idle_timer = NULL;
    }
    idle_timer = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0, q);
    dispatch_source_set_timer(idle_timer, dispatch_time(DISPATCH_TIME_NOW, 8 * NSEC_PER_SEC), DISPATCH_TIME_FOREVER, NSEC_PER_SEC);
    dispatch_source_set_event_handler(idle_timer, ^{
        exit(0);
    });
    dispatch_resume(idle_timer);
}

int main(int argc, char **argv)
{
    if (argc > 1 && strcmp(argv[1], "--once") == 0)
        return load_firmware() < 0 ? 1 : 0;

    dispatch_queue_t q = dispatch_queue_create("com.github.apple-silicon-printer-drivers.foo2-firmware", DISPATCH_QUEUE_SERIAL);

    xpc_set_event_stream_handler("com.apple.iokit.matching", q, ^(xpc_object_t event) {
        (void)event;
        if (idle_timer) {
            dispatch_source_cancel(idle_timer);
            dispatch_release(idle_timer);
            idle_timer = NULL;
        }
        logmsg("USB event");
        sleep(PLUG_SECONDS);
        load_firmware();
        arm_exit(q);
    });

    dispatch_async(q, ^{ arm_exit(q); });
    dispatch_main();
    return 0;
}
