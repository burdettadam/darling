/* Check dynamic loading and service configuration without invoking plugin policy. */
#pragma once
#include <dlfcn.h>
#include <errno.h>
#include <security/pam_appl.h>
#include <stdio.h>
#include <string.h>

static int reject_pam_prompt(int count, const struct pam_message **messages,
                             struct pam_response **responses, void *data)
{
    (void)count;
    (void)messages;
    (void)responses;
    ++*(int *)data;
    return PAM_CONV_ERR;
}

/* Configuration and module loading only. Never dispatch a PAM facility. */
static int check_pam_service(void)
{
    static const char *const modules[] = {
        "/usr/lib/pam/pam_opendirectory.so.2",
        "/usr/lib/pam/pam_deny.so.2",
        "/usr/lib/pam/pam_uwtmp.so.2"
    };
    int calls = 0;
    struct pam_conv conversation = { reject_pam_prompt, &calls };
    pam_handle_t *handle = NULL;
    int status = pam_start("sudo", "guest", &conversation, &handle);
    if (status != PAM_SUCCESS || !handle) {
        fprintf(stderr, "FAIL opening PAM service: %d (errno=%d)\n", status, errno);
        return 1;
    }
    const void *service = NULL, *user = NULL;
    int matched = pam_get_item(handle, PAM_SERVICE, &service) == PAM_SUCCESS &&
        service && !strcmp(service, "sudo") &&
        pam_get_item(handle, PAM_USER, &user) == PAM_SUCCESS && user && !strcmp(user, "guest");
    for (size_t i = 0; i < sizeof(modules) / sizeof(modules[0]); ++i) {
        void *module = dlopen(modules[i], RTLD_NOLOAD | RTLD_LOCAL | RTLD_NOW);
        if (!module || dlclose(module) != 0) {
            fprintf(stderr, "FAIL observing loaded PAM module %s\n", modules[i]);
            matched = 0;
            break;
        }
    }
    int ended = pam_end(handle, PAM_SUCCESS);
    if (!matched || ended != PAM_SUCCESS || calls != 0) {
        fprintf(stderr, "FAIL PAM service identity=%d end=%d prompts=%d\n", matched, ended, calls);
        return 1;
    }
    return 0;
}

/* Resolve only exports on this bundle. Do not call plugin callbacks. */
typedef int (*bundle_export_check)(const char *, const void *);

static int check_bundle_exports(const char *path, const char *const *exports, size_t count,
                                bundle_export_check check)
{
    void *handle = dlopen(path, RTLD_NOW | RTLD_LOCAL | RTLD_FIRST);
    if (!handle) {
        const char *error = dlerror();
        fprintf(stderr, "FAIL opening %s: %.256s\n", path, error ? error : "unknown error");
        return 1;
    }
    int failed = 0;
    for (size_t i = 0; i < count; ++i) {
        const void *address = dlsym(handle, exports[i]);
        if (!address || (check && !check(exports[i], address))) {
            fprintf(stderr, "FAIL checking %s export %s\n", path, exports[i]);
            failed = 1;
            break;
        }
    }
    if (dlclose(handle) != 0) {
        fputs("FAIL closing plugin bundle\n", stderr);
        return 1;
    }
    return failed;
}

static int check_policy_bundle(const char *path, bundle_export_check check)
{
    static const char *const exports[] = {"sudoers_policy", "sudoers_io", "sudoers_audit"};
    return check_bundle_exports(path, exports, sizeof(exports) / sizeof(exports[0]), check);
}
