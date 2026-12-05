// Console-owned recurrence and current time; independent of model promises.
static int schedule_interval, schedule_dispatch;
static double schedule_due;
static char schedule_prompt[2048];

static void runtime_clock(char* text, size_t size) {
    int zone = 0, summer = 0;
    int known = sceSystemServiceParamGetInt(ORBIS_SYSTEM_SERVICE_PARAM_ID_TIME_ZONE, &zone) == 0;
    if (!known || zone < -840 || zone > 840) zone = 0, known = 0;
    if (known) sceSystemServiceParamGetInt(ORBIS_SYSTEM_SERVICE_PARAM_ID_SUMMERTIME, &summer);
    int offset = zone + (summer ? 60 : 0);
    time_t stamp = time(NULL) + offset * 60;
    struct tm tm;
    gmtime_r(&stamp, &tm);
    char date[48];
    strftime(date, sizeof(date), "%Y-%m-%d %I:%M:%S %p", &tm);
    snprintf(text, size, "Device clock: %s UTC%+03d:%02d (%s). Use this timestamp for the current time. "
             "Never invent live weather or traffic. Only report live conditions from a successful current data fetch; "
             "otherwise say live data is unavailable. A promise to repeat is not a registered schedule.",
             date, offset / 60, abs(offset) % 60, known ? "console local time" : "timezone unavailable; UTC");
}

static void runtime_live_data(char* text, size_t size) {
    text[0] = 0;
    FILE* f = fopen("/data/garlic_live_context.txt", "r");
    if (!f) return;
    long stamp = 0;
    if (fscanf(f, "%ld\n", &stamp) != 1 || stamp <= 0 || labs((long)time(NULL) - stamp) > 180) {
        fclose(f);
        return;
    }
    size_t n = fread(text, 1, size - 1, f);
    text[n] = 0;
    fclose(f);
}

static int schedule_save(void) {
    FILE* f = fopen("/data/garlic_schedule.txt", "w");
    if (!f) return 0;
    int ok = fprintf(f, "%d\n%s", schedule_interval, schedule_prompt) >= 0;
    return fclose(f) == 0 && ok;
}

static void schedule_stop(void) {
    if (!schedule_interval) return;
    schedule_interval = 0;
    schedule_prompt[0] = 0;
    if (!schedule_save()) unlink("/data/garlic_schedule.txt");
    activity_add("Recurring task stopped");
}

static void schedule_load(void) {
    FILE* f = fopen("/data/garlic_schedule.txt", "r");
    if (!f) return;
    if (fscanf(f, "%d\n", &schedule_interval) == 1) {
        size_t n = fread(schedule_prompt, 1, sizeof(schedule_prompt) - 1, f);
        schedule_prompt[n] = 0;
        if (schedule_interval < 10 || schedule_interval > 86400 || !n) schedule_interval = 0;
    }
    fclose(f);
    schedule_due = now() + schedule_interval;
    if (schedule_interval) activity_add("Recurring task restored; Circle stops it");
}

static int schedule_request(const char* text) {
    char lower[2048];
    size_t n = strlen(text);
    if (n >= sizeof(lower)) n = sizeof(lower) - 1;
    for (size_t i = 0; i < n; i++) lower[i] = text[i] >= 'A' && text[i] <= 'Z' ? text[i] + 32 : text[i];
    lower[n] = 0;
    if (schedule_interval && (!strcmp(lower, "stop") || !strcmp(lower, "stop task") ||
        !strcmp(lower, "stop monitoring") || !strcmp(lower, "cancel task"))) {
        schedule_stop();
        Msg* m = msg_new(MSG_AI);
        const char* reply = "The recurring task is stopped.";
        msg_append(m, reply, strlen(reply));
        return 1;
    }
    const char* p = strstr(lower, "every ");
    int seconds = 0;
    if (p) p += 6;
    else if (strstr(lower, "interval")) {
        // Find a number followed by an interval unit, not an address earlier in the request.
        for (p = lower; *p; p++) {
            if (*p < '0' || *p > '9') continue;
            char* end;
            strtol(p, &end, 10);
            while (*end == ' ') end++;
            if (*end == 's' || *end == 'm') break;
            p = end;
            if (!*p) break;
        }
    }
    if (p && *p) {
        char* end;
        long amount = strtol(p, &end, 10);
        while (*end == ' ') end++;
        if (amount > 0 && amount <= 86400) {
            if (*end == 's') seconds = (int)amount;
            else if (*end == 'm' && amount <= 1440) seconds = (int)amount * 60;
        }
    }
    if (seconds >= 10 && seconds <= 86400) {
        schedule_interval = seconds;
        snprintf(schedule_prompt, sizeof(schedule_prompt), "%s", text);
        schedule_due = now() + seconds;
        int saved = schedule_save();
        char note[200];
        snprintf(note, sizeof(note), "Task scheduled every %d seconds while DarkGarlic is open. Circle stops it. %s", seconds,
                 saved ? "Saved for restart. Busy runs do not overlap." : "Could not save; this session only.");
        Msg* m = msg_new(MSG_NOTE);
        msg_append(m, note, strlen(note));
        activity_add(note);
    }
    return 0;
}
