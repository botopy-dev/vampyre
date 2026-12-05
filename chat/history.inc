// Local PS4 project and chat history. The index is small; conversations are separate files.
#define HISTORY_DIR "/data/garlic_history"
#define HISTORY_INDEX HISTORY_DIR "/index.bin"
typedef struct { int id; char name[64]; } LocalProject;
typedef struct { int id, project; char title[96]; } LocalChat;
static LocalProject local_projects[12];
static LocalChat local_chats[64];
static int local_projects_n, local_chats_n, history_next = 1;

static void history_sidebar_build(void) {
    sidebar_count = 0;
    sidebar_labels[sidebar_count] = "+ New chat";
    sidebar_types[sidebar_count] = 1;
    sidebar_ids[sidebar_count++] = 0;
    sidebar_labels[sidebar_count] = "+ New project";
    sidebar_types[sidebar_count] = 2;
    sidebar_ids[sidebar_count++] = 0;
    for (int i = 0; i < local_projects_n && sidebar_count < 13; i++) {
        sidebar_labels[sidebar_count] = local_projects[i].name;
        sidebar_types[sidebar_count] = 3;
        sidebar_ids[sidebar_count++] = local_projects[i].id;
    }
    for (int i = local_chats_n - 1; i >= 0 && sidebar_count < 24; i--) {
        sidebar_labels[sidebar_count] = local_chats[i].title;
        sidebar_types[sidebar_count] = 4;
        sidebar_ids[sidebar_count++] = local_chats[i].id;
    }
    if (sidebar_selected >= sidebar_count) sidebar_selected = sidebar_count - 1;
}

static void history_index_save(void) {
    mkdir(HISTORY_DIR, 0777);
    FILE* f = fopen(HISTORY_INDEX ".new", "wb");
    if (!f) return;
    const uint32_t header[4] = {0x48434744u, (uint32_t)history_next, (uint32_t)local_projects_n, (uint32_t)local_chats_n};
    int ok = fwrite(header, sizeof(header), 1, f) == 1;
    ok &= fwrite(local_projects, sizeof(LocalProject), local_projects_n, f) == (size_t)local_projects_n;
    ok &= fwrite(local_chats, sizeof(LocalChat), local_chats_n, f) == (size_t)local_chats_n;
    if (fclose(f) != 0) ok = 0;
    if (ok) rename(HISTORY_INDEX ".new", HISTORY_INDEX);
    else unlink(HISTORY_INDEX ".new");
}

static void history_load_index(void) {
    FILE* f = fopen(HISTORY_INDEX, "rb");
    if (f) {
        uint32_t h[4];
        if (fread(h, sizeof(h), 1, f) == 1 && h[0] == 0x48434744u && h[1] > 0 && h[1] < 1000000 &&
            h[2] <= 12 && h[3] <= 64 &&
            fread(local_projects, sizeof(LocalProject), h[2], f) == h[2] &&
            fread(local_chats, sizeof(LocalChat), h[3], f) == h[3]) {
            history_next = (int)h[1];
            local_projects_n = (int)h[2];
            local_chats_n = (int)h[3];
            for (int i = 0; i < local_projects_n; i++) local_projects[i].name[63] = 0;
            for (int i = 0; i < local_chats_n; i++) local_chats[i].title[95] = 0;
        }
        fclose(f);
    }
    history_sidebar_build();
    say("history: %d projects, %d chats", local_projects_n, local_chats_n);
}

static void history_path(char* path, size_t n, int id) {
    snprintf(path, n, HISTORY_DIR "/%06d.chat", id);
}

static void history_save_current(void) {
    if (!n_msgs) return;
    if (!history_current) {
        if (local_chats_n == 64) {
            char old[128];
            history_path(old, sizeof(old), local_chats[0].id);
            unlink(old);
            memmove(local_chats, local_chats + 1, 63 * sizeof(LocalChat));
            local_chats_n--;
        }
        history_current = history_next++;
        LocalChat* c = &local_chats[local_chats_n++];
        memset(c, 0, sizeof(*c));
        c->id = history_current;
        c->project = history_project;
        for (int i = 0; i < n_msgs; i++) if (msgs[i].who == MSG_USER && msgs[i].len) {
            snprintf(c->title, sizeof(c->title), "%.87s", msgs[i].text);
            for (char* p = c->title; *p; p++) if (*p == '\n' || *p == '\r') *p = ' ';
            break;
        }
        if (!c->title[0]) snprintf(c->title, sizeof(c->title), "New chat %d", c->id);
    }
    mkdir(HISTORY_DIR, 0777);
    char path[128], tmp[136];
    history_path(path, sizeof(path), history_current);
    snprintf(tmp, sizeof(tmp), "%s.new", path);
    FILE* f = fopen(tmp, "wb");
    if (!f) return;
    uint32_t h[2] = {0x43434744u, (uint32_t)n_msgs};
    int ok = fwrite(h, sizeof(h), 1, f) == 1;
    for (int i = 0; i < n_msgs && ok; i++) {
        uint32_t m[2] = {(uint32_t)msgs[i].who, (uint32_t)msgs[i].len};
        if (m[1] > 131072) m[1] = 131072;
        ok = fwrite(m, sizeof(m), 1, f) == 1 && fwrite(msgs[i].text, 1, m[1], f) == m[1];
    }
    if (fclose(f) != 0) ok = 0;
    if (ok) rename(tmp, path);
    else unlink(tmp);
    for (int i = 0; i < local_chats_n; i++) if (local_chats[i].id == history_current) {
        LocalChat saved = local_chats[i];
        memmove(local_chats + i, local_chats + i + 1, (local_chats_n - i - 1) * sizeof(LocalChat));
        local_chats[local_chats_n - 1] = saved;
        break;
    }
    history_index_save();
    history_sidebar_build();
}

static void history_new_chat(int project) {
    history_save_current();
    history_current = 0;
    history_project = project;
    history_replay = 0;
    msgs_clear();
    pos = 0;
    need_close = 0;
    api_snap_n = 0;
    view.scroll = 0;
    activity_count = 0;
    sidebar_focus = 0;
}

static void history_open_chat(int id) {
    char path[128];
    history_path(path, sizeof(path), id);
    FILE* f = fopen(path, "rb");
    if (!f) return;
    uint32_t h[2];
    if (fread(h, sizeof(h), 1, f) != 1 || h[0] != 0x43434744u || h[1] > MAX_MSGS) { fclose(f); return; }
    history_save_current();
    msgs_clear();
    history_current = id;
    for (int i = 0; i < local_chats_n; i++) if (local_chats[i].id == id) history_project = local_chats[i].project;
    for (uint32_t i = 0; i < h[1]; i++) {
        uint32_t m[2];
        if (fread(m, sizeof(m), 1, f) != 1 || m[0] > MSG_NOTE || m[1] > 131072) break;
        char* text = malloc(m[1] + 1);
        if (!text) break;
        if (fread(text, 1, m[1], f) != m[1]) { free(text); break; }
        Msg* dest = msg_new((int)m[0]);
        msg_append(dest, text, m[1]);
        free(text);
    }
    fclose(f);
    pos = 0;
    need_close = 0;
    api_snap_n = 0;
    history_replay = 1;
    view.scroll = 0;
    sidebar_focus = 0;
}

static void history_sidebar_select(void) {
    if (sidebar_selected < 0 || sidebar_selected >= sidebar_count) return;
    int kind = sidebar_types[sidebar_selected], id = sidebar_ids[sidebar_selected];
    if (kind == 1) history_new_chat(history_project);
    else if (kind == 2 && local_projects_n < 12) {
        char name[64] = "";
        if (!keyboard(name, 55, 0) || !name[0]) return;
        for (char* p = name; *p; p++) if (*p == '\n' || *p == '\r') *p = ' ';
        int id = history_next++;
        local_projects[local_projects_n].id = id;
        snprintf(local_projects[local_projects_n++].name, 64, "%s", name);
        history_index_save();
        history_sidebar_build();
        history_new_chat(id);
    } else if (kind == 3) history_new_chat(id);
    else if (kind == 4 && id != history_current) history_open_chat(id);
    else sidebar_focus = 0;
}
