#pragma once

#include <stdbool.h>
#include <string.h>
#include <utmpx.h>

static bool active_accounting(const char *terminal, struct utmpx *copy)
{
    struct utmpx query = {0}, *entry;
    bool found;
    if (strlen(terminal) >= sizeof(query.ut_line))
        return false;
    memcpy(query.ut_line, terminal, strlen(terminal) + 1);
    setutxent();
    entry = getutxline(&query);
    found = entry != NULL;
    if (found)
        *copy = *entry;
    endutxent();
    return found;
}

static bool same_accounting(const struct utmpx *left, const struct utmpx *right)
{
    return left->ut_type == right->ut_type && left->ut_pid == right->ut_pid &&
        memcmp(left->ut_id, right->ut_id, sizeof(left->ut_id)) == 0 &&
        memcmp(left->ut_user, right->ut_user, sizeof(left->ut_user)) == 0 &&
        memcmp(left->ut_line, right->ut_line, sizeof(left->ut_line)) == 0;
}

static bool closed_accounting(const struct utmpx *opened)
{
    bool found = false;
    struct utmpx *entry;
    setutxent();
    while ((entry = getutxent()) != NULL) {
        if (entry->ut_type == DEAD_PROCESS && entry->ut_pid == opened->ut_pid &&
            memcmp(entry->ut_id, opened->ut_id, sizeof(entry->ut_id)) == 0) {
            found = true;
            break;
        }
    }
    endutxent();
    return found;
}
