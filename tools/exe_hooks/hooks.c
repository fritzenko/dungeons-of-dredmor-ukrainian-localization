/*
 * Ukrainian localization hooks for Dungeons of Dredmor.exe (32-bit, image base 0x400000, no ASLR).
 *
 * The code is compiled into a flat blob that lives at a fixed address inside the ".ua" section
 * (see build_hooks.py) and is wired into the game by patch_exe.py. It uses no CRT and no imports:
 * everything it needs is called at the game's own addresses.
 *
 *  1. Text fitting. The game draws every text at a fixed font size and never checks the box, so
 *     longer Ukrainian texts leave their frames. The fit_* hooks pick the largest font that fits.
 *  2. Text input. The game keeps only the low byte of a typed character. The input_* hooks store
 *     UTF-8, which is what the game's font renderer expects.
 *  3. Monster lookup. The game looks its own monsters up by their display name ("Lord Dredmor"),
 *     which is translated now, while saved games store the display name.
 *  4. Names of the Diggle Gods. They are keys shared by the room and spell data, so they stay
 *     English there and are translated only where they are shown.
 */

typedef unsigned int  u32;
typedef unsigned char u8;
typedef struct { u32 proxy; union { char buf[16]; const char *ptr; } d; u32 len, cap; } Str;   /* the game's std::string */

/* ---- game functions and data ------------------------------------------------------------- */
typedef void *(__cdecl *OpenFontFn)(const char *path, int size);
typedef int   (__cdecl *TextWidthFn)(const char *s, void *font);
typedef int   (__cdecl *BoxHeightFn)(const char *s, void *font, int width);
typedef int   (__cdecl *DrawBoxFn)(const char *s, int x, int y, int x2, int y2, void *font, u32 color, void *surf);
typedef int   (__cdecl *BoxMeasureFn)(const char *s, int x, int y, int x2, int y2, void *font);
typedef void  (__cdecl *DrawLineFn)(int xc, int y, const char *s, void *surf);
typedef void *(__cdecl *FindMonsterFn)(const char *name);
typedef void *(__cdecl *ConcatFn)(void *out, const char *prefix, const Str *s);
typedef void *(__fastcall *StrAppendFn)(void *str, int edx, const char *s, u32 len);

#define TTF_OpenFont   ((OpenFontFn) 0x0056C824)
#define text_width     ((TextWidthFn)0x0054AD50)
#define box_height     ((BoxHeightFn)0x0054C2C0)
#define draw_box       ((DrawBoxFn)  0x0054B360)   /* word wrap, left aligned; returns the height */
#define draw_box_mid   ((DrawBoxFn)  0x0054BD40)   /* word wrap, centred */
#define measure_box    ((BoxMeasureFn)0x0054B8A0)  /* the height draw_box would return */
#define draw_line32    ((DrawLineFn) 0x0054A150)   /* one centred line, always in FONT_32 */
#define monster_by_display_name ((FindMonsterFn)0x004B5590)
#define monster_by_name         ((FindMonsterFn)0x004B5700)
#define concat         ((ConcatFn)   0x00433790)   /* out = prefix + s */
#define str_append     ((StrAppendFn)0x0040B3B0)

#define FONT_32        (*(void **)0x006079E4)
#define FONT_18A       (*(void **)0x006079D8)
#define FONT_18B       (*(void **)0x006079E8)
#define FONT_14        (*(void **)0x006079DC)

#define MENU_STR       ((void *)0x005FC3C4)        /* std::string edited in the main menu */
#define MENU_STR_LEN   (*(u32 *)0x005FC3D8)
#define MENU_STR_CAP   (*(u32 *)0x005FC3DC)
#define MENU_STR_DATA  (MENU_STR_CAP >= 16 ? *(u8 **)0x005FC3C8 : (u8 *)0x005FC3C8)

/* zero-filled tail of .data that the game does not use: 0x609E18..0x609FFF */
#define FONT_CACHE     ((void **)0x00609E20)       /* indexed by point size, 0..39 */

/* ---- 1. text fitting --------------------------------------------------------------------- */
static void *font_of_size(int size, void *fallback)
{
    if (!FONT_CACHE[size])
        FONT_CACHE[size] = TTF_OpenFont("fonts/Austin.ttf", size);
    return FONT_CACHE[size] ? FONT_CACHE[size] : fallback;
}

static void *fit_font(const char *s, void *font, int width, int height)
{
    int size = font == FONT_32 ? 32 : font == FONT_14 ? 14 : 18;
    void *f = font;
    while (s && box_height(s, f, width) > height && size > 12)
        f = font_of_size(--size, font);
    return f;
}

/* replaces draw_box / draw_box_mid at call sites whose x2,y2 describe the real frame */
int __cdecl fit_box(const char *s, int x, int y, int x2, int y2, void *font, u32 color, void *surf)
{
    return draw_box(s, x, y, x2, y2, fit_font(s, font, x2 - x, y2 - y), color, surf);
}

int __cdecl fit_box_mid(const char *s, int x, int y, int x2, int y2, void *font, u32 color, void *surf)
{
    return draw_box_mid(s, x, y, x2, y2, fit_font(s, font, x2 - x, y2 - y), color, surf);
}

/* skill description on the skill selection screen: the parchment is 12 px taller than y2 says */
int __cdecl fit_skill_text(const char *s, int x, int y, int x2, int y2, void *font, u32 color, void *surf)
{
    return draw_box(s, x, y, x2, y2, fit_font(s, font, x2 - x, y2 - y + 12), color, surf);
}

/* quest log: four entries share a 360 px page; an entry must also be as tall as its two buttons.
 * The game measures the entries again when it looks for the clicked button, so both must agree. */
#define QUEST_H 80
#define QUEST_GAP 8
#define QUEST_MIN_H 62
static int quest_height(int h)
{
    h += QUEST_GAP;
    return h < QUEST_MIN_H ? QUEST_MIN_H : h;
}

int __cdecl fit_quest_entry(const char *s, int x, int y, int x2, int y2, void *font, u32 color, void *surf)
{
    int h = draw_box(s, x, y, x2, y2, fit_font(s, font, x2 - x, QUEST_H), color, surf);
    return quest_height(h);
}

int __cdecl fit_quest_measure(const char *s, int x, int y, int x2, int y2, void *font)
{
    int h = measure_box(s, x, y, x2, y2, fit_font(s, font, x2 - x, QUEST_H));
    return quest_height(h);
}

/* quest reward: the text is centred around a point, first measured, then drawn */
#define REWARD_H 112
int __cdecl fit_reward_height(const char *s, void *font, int width)
{
    return box_height(s, fit_font(s, font, width, REWARD_H), width);
}

int __cdecl fit_reward_draw(const char *s, int x, int y, int x2, int y2, void *font, u32 color, void *surf)
{
    return draw_box_mid(s, x, y, x2, y2, fit_font(s, font, x2 - x, REWARD_H), color, surf);
}

/* skill name on the skill selection screen: one line, 344 px between the frame and the description */
void __cdecl fit_skill_name(int xc, int y, const char *s, void *surf)
{
    void *old = FONT_32, *f = old;
    int size = 32;
    while (text_width(s, f) > 344 && size > 16)
        f = font_of_size(--size, old);
    FONT_32 = f;
    draw_line32(xc, y + (32 - size) / 2, s, surf);
    FONT_32 = old;
}

/* ---- 2. text input ----------------------------------------------------------------------- */
#define NAME_MAX_CHARS 14      /* the game's own limit, now in characters instead of bytes */
#define NAME_MAX_WIDTH 280     /* the input field is 300 px wide and also shows a cursor */

static int allowed(u32 cp)
{
    const char *p = "<>:\"\\/|?*._";
    if (cp < 32 || cp == 127 || (cp >= 0xD800 && cp < 0xE000))
        return 0;
    for (; *p; p++)
        if (cp == (u8)*p)
            return 0;
    return 1;
}

static int utf8(u32 cp, u8 *out)
{
    if (cp < 0x80)  { out[0] = (u8)cp; return 1; }
    if (cp < 0x800) { out[0] = (u8)(0xC0 | cp >> 6); out[1] = (u8)(0x80 | cp & 63); return 2; }
    out[0] = (u8)(0xE0 | cp >> 12);
    out[1] = (u8)(0x80 | cp >> 6 & 63);
    out[2] = (u8)(0x80 | cp & 63);
    return 3;
}

/* hero name: append one typed character; returns 0 if it was not accepted */
int __cdecl input_name_append(u8 *buf, int *len, u32 cp)
{
    int n = 0, chars = 0;
    if (!allowed(cp))
        return 0;
    for (; buf[n]; n++)
        if ((buf[n] & 0xC0) != 0x80)
            chars++;
    if (chars >= NAME_MAX_CHARS || n > 45)
        return 0;
    *len = n + utf8(cp, buf + n);
    buf[*len] = 0;
    if (text_width((char *)buf, FONT_32) > NAME_MAX_WIDTH) {
        buf[n] = 0;
        *len = n;
        return 0;
    }
    return 1;
}

/* hero name: remove one whole character */
void __cdecl input_name_backspace(u8 *buf, int *len)
{
    int n = 0;
    while (buf[n])
        n++;
    while (n > 0 && (buf[--n] & 0xC0) == 0x80)
        ;
    buf[n] = 0;
    *len = n;
}

/* main menu text: append one typed character */
void __cdecl input_menu_append(u32 cp)
{
    u8 b[4];
    if (allowed(cp))
        str_append(MENU_STR, 0, (char *)b, utf8(cp, b));
}

/* main menu text: length without the last whole character */
u32 __cdecl input_menu_backspace(void)
{
    u32 n = MENU_STR_LEN;
    u8 *p = MENU_STR_DATA;
    while (n > 0 && (p[--n] & 0xC0) == 0x80)
        ;
    return n;
}

/* ---- 3. monster lookup ------------------------------------------------------------------- */
void *__cdecl find_monster(const char *name)
{
    void *m = monster_by_name(name);
    return m ? m : monster_by_display_name(name);
}

/* ---- 4. names of the Diggle Gods ---------------------------------------------------------- */
static const struct { const char *en, *of, *to; } GODS[] = {
    { "Diggle God of Death",     "Бога Смерті Дігглів",     "Богові Смерті Дігглів" },
    { "Diggle God of War",       "Бога Війни Дігглів",      "Богові Війни Дігглів" },
    { "Diggle God of Fertility", "Бога Родючості Дігглів",  "Богові Родючості Дігглів" },
    { "Diggle God of Digging",   "Бога Копання Дігглів",    "Богові Копання Дігглів" },
    { "Diggle God of Secrets",   "Бога Таємниць Дігглів",   "Богові Таємниць Дігглів" },
    { "Diggle Devil",            "Діггла-Диявола",          "Дігглові-Дияволу" },
};

static void *god_text(void *out, const char *prefix, const Str *name, int dative)
{
    const char *s = name->cap >= 16 ? name->d.ptr : name->d.buf, *a, *b;
    Str ua;
    int i;
    for (i = 0; i < sizeof GODS / sizeof GODS[0]; i++) {
        for (a = GODS[i].en, b = s; *a && *a == *b; a++, b++)
            ;
        if (*a || *b)
            continue;
        ua.d.ptr = a = dative ? GODS[i].to : GODS[i].of;
        while (*a)
            a++;
        ua.len = a - ua.d.ptr;
        ua.cap = ua.len | 16;       /* >= 16: the text is behind the pointer */
        return concat(out, prefix, &ua);
    }
    return concat(out, prefix, name);
}

void *__cdecl god_statue(void *out, const char *prefix, const Str *name) { return god_text(out, prefix, name, 0); }
void *__cdecl god_pray(void *out, const char *prefix, const Str *name)   { return god_text(out, prefix, name, 1); }

/* keeps the linker from dropping anything; never called */
void *const entry_table[] = {
    fit_box, fit_box_mid, fit_skill_text, fit_quest_entry, fit_quest_measure, fit_reward_height, fit_reward_draw, fit_skill_name,
    input_name_append, input_name_backspace, input_menu_append, input_menu_backspace, find_monster,
    god_statue, god_pray,
};
int __cdecl hooks_entry(int i) { return (int)entry_table[i]; }
