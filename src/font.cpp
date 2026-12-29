#include "font.hpp"
#include <algorithm>
#include <sstream>

namespace vc {

// Crisp 5x7 LucasArts-inspired bitmap font (ASCII 32..126)
static const uint8_t FONT_5X7[95][7] = {
    {0x00,0x00,0x00,0x00,0x00,0x00,0x00}, // ' '
    {0x04,0x04,0x04,0x04,0x04,0x00,0x04}, // '!'
    {0x0A,0x0A,0x0A,0x00,0x00,0x00,0x00}, // '"'
    {0x0A,0x1F,0x0A,0x0A,0x1F,0x0A,0x00}, // '#'
    {0x04,0x0F,0x14,0x0E,0x05,0x1E,0x04}, // '$'
    {0x18,0x19,0x02,0x04,0x08,0x13,0x03}, // '%'
    {0x0C,0x12,0x14,0x08,0x15,0x12,0x0D}, // '&'
    {0x06,0x04,0x08,0x00,0x00,0x00,0x00}, // '''
    {0x02,0x04,0x08,0x08,0x08,0x04,0x02}, // '('
    {0x08,0x04,0x02,0x02,0x02,0x04,0x08}, // ')'
    {0x00,0x0A,0x04,0x1F,0x04,0x0A,0x00}, // '*'
    {0x00,0x04,0x04,0x1F,0x04,0x04,0x00}, // '+'
    {0x00,0x00,0x00,0x00,0x06,0x04,0x08}, // ','
    {0x00,0x00,0x00,0x1F,0x00,0x00,0x00}, // '-'
    {0x00,0x00,0x00,0x00,0x00,0x06,0x06}, // '.'
    {0x01,0x02,0x02,0x04,0x08,0x08,0x10}, // '/'
    {0x0E,0x11,0x13,0x15,0x19,0x11,0x0E}, // '0'
    {0x04,0x0C,0x04,0x04,0x04,0x04,0x0E}, // '1'
    {0x0E,0x11,0x01,0x06,0x08,0x10,0x1F}, // '2'
    {0x1E,0x01,0x01,0x0E,0x01,0x01,0x1E}, // '3'
    {0x02,0x06,0x0A,0x12,0x1F,0x02,0x02}, // '4'
    {0x1F,0x10,0x1E,0x01,0x01,0x11,0x0E}, // '5'
    {0x06,0x08,0x10,0x1E,0x11,0x11,0x0E}, // '6'
    {0x1F,0x01,0x02,0x04,0x08,0x08,0x08}, // '7'
    {0x0E,0x11,0x11,0x0E,0x11,0x11,0x0E}, // '8'
    {0x0E,0x11,0x11,0x0F,0x01,0x02,0x0C}, // '9'
    {0x00,0x06,0x06,0x00,0x06,0x06,0x00}, // ':'
    {0x00,0x06,0x06,0x00,0x06,0x04,0x08}, // ';'
    {0x02,0x04,0x08,0x10,0x08,0x04,0x02}, // '<'
    {0x00,0x00,0x1F,0x00,0x1F,0x00,0x00}, // '='
    {0x08,0x04,0x02,0x01,0x02,0x04,0x08}, // '>'
    {0x0E,0x11,0x01,0x06,0x04,0x00,0x04}, // '?'
    {0x0E,0x11,0x17,0x15,0x17,0x10,0x0E}, // '@'
    {0x0E,0x11,0x11,0x1F,0x11,0x11,0x11}, // 'A'
    {0x1E,0x11,0x11,0x1E,0x11,0x11,0x1E}, // 'B'
    {0x0E,0x11,0x10,0x10,0x10,0x11,0x0E}, // 'C'
    {0x1C,0x12,0x11,0x11,0x11,0x12,0x1C}, // 'D'
    {0x1F,0x10,0x10,0x1E,0x10,0x10,0x1F}, // 'E'
    {0x1F,0x10,0x10,0x1E,0x10,0x10,0x10}, // 'F'
    {0x0E,0x11,0x10,0x17,0x11,0x11,0x0F}, // 'G'
    {0x11,0x11,0x11,0x1F,0x11,0x11,0x11}, // 'H'
    {0x0E,0x04,0x04,0x04,0x04,0x04,0x0E}, // 'I'
    {0x07,0x02,0x02,0x02,0x12,0x12,0x0C}, // 'J'
    {0x11,0x12,0x14,0x18,0x14,0x12,0x11}, // 'K'
    {0x10,0x10,0x10,0x10,0x10,0x10,0x1F}, // 'L'
    {0x11,0x1B,0x15,0x15,0x11,0x11,0x11}, // 'M'
    {0x11,0x19,0x15,0x13,0x11,0x11,0x11}, // 'N'
    {0x0E,0x11,0x11,0x11,0x11,0x11,0x0E}, // 'O'
    {0x1E,0x11,0x11,0x1E,0x10,0x10,0x10}, // 'P'
    {0x0E,0x11,0x11,0x11,0x15,0x12,0x0D}, // 'Q'
    {0x1E,0x11,0x11,0x1E,0x14,0x12,0x11}, // 'R'
    {0x0F,0x10,0x10,0x0E,0x01,0x01,0x1E}, // 'S'
    {0x1F,0x04,0x04,0x04,0x04,0x04,0x04}, // 'T'
    {0x11,0x11,0x11,0x11,0x11,0x11,0x0E}, // 'U'
    {0x11,0x11,0x11,0x11,0x11,0x0A,0x04}, // 'V'
    {0x11,0x11,0x11,0x15,0x15,0x1B,0x11}, // 'W'
    {0x11,0x11,0x0A,0x04,0x0A,0x11,0x11}, // 'X'
    {0x11,0x11,0x0A,0x04,0x04,0x04,0x04}, // 'Y'
    {0x1F,0x01,0x02,0x04,0x08,0x10,0x1F}, // 'Z'
    {0x0E,0x08,0x08,0x08,0x08,0x08,0x0E}, // '['
    {0x10,0x08,0x08,0x04,0x02,0x02,0x01}, // '\'
    {0x0E,0x02,0x02,0x02,0x02,0x02,0x0E}, // ']'
    {0x04,0x0A,0x11,0x00,0x00,0x00,0x00}, // '^'
    {0x00,0x00,0x00,0x00,0x00,0x00,0x1F}, // '_'
    {0x08,0x04,0x02,0x00,0x00,0x00,0x00}, // '`'
    {0x00,0x00,0x0E,0x01,0x0F,0x11,0x0F}, // 'a'
    {0x10,0x10,0x1E,0x11,0x11,0x11,0x1E}, // 'b'
    {0x00,0x00,0x0E,0x10,0x10,0x11,0x0E}, // 'c'
    {0x01,0x01,0x0F,0x11,0x11,0x11,0x0F}, // 'd'
    {0x00,0x00,0x0E,0x11,0x1F,0x10,0x0E}, // 'e'
    {0x06,0x08,0x1E,0x08,0x08,0x08,0x08}, // 'f'
    {0x00,0x00,0x0F,0x11,0x0F,0x01,0x0E}, // 'g'
    {0x10,0x10,0x1E,0x11,0x11,0x11,0x11}, // 'h'
    {0x04,0x00,0x0C,0x04,0x04,0x04,0x0E}, // 'i'
    {0x02,0x00,0x06,0x02,0x02,0x12,0x0C}, // 'j'
    {0x10,0x10,0x12,0x14,0x18,0x14,0x12}, // 'k'
    {0x0C,0x04,0x04,0x04,0x04,0x04,0x0E}, // 'l'
    {0x00,0x00,0x1A,0x15,0x15,0x15,0x15}, // 'm'
    {0x00,0x00,0x1E,0x11,0x11,0x11,0x11}, // 'n'
    {0x00,0x00,0x0E,0x11,0x11,0x11,0x0E}, // 'o'
    {0x00,0x00,0x1E,0x11,0x1E,0x10,0x10}, // 'p'
    {0x00,0x00,0x0F,0x11,0x0F,0x01,0x01}, // 'q'
    {0x00,0x00,0x16,0x19,0x10,0x10,0x10}, // 'r'
    {0x00,0x00,0x0F,0x10,0x0E,0x01,0x1E}, // 's'
    {0x08,0x08,0x1E,0x08,0x08,0x09,0x06}, // 't'
    {0x00,0x00,0x11,0x11,0x11,0x13,0x0D}, // 'u'
    {0x00,0x00,0x11,0x11,0x11,0x0A,0x04}, // 'v'
    {0x00,0x00,0x11,0x11,0x15,0x15,0x0A}, // 'w'
    {0x00,0x00,0x11,0x0A,0x04,0x0A,0x11}, // 'x'
    {0x00,0x00,0x11,0x11,0x0F,0x01,0x0E}, // 'y'
    {0x00,0x00,0x1F,0x02,0x04,0x08,0x1F}, // 'z'
    {0x02,0x04,0x04,0x08,0x04,0x04,0x02}, // '{'
    {0x04,0x04,0x04,0x04,0x04,0x04,0x04}, // '|'
    {0x08,0x04,0x04,0x02,0x04,0x04,0x08}, // '}'
    {0x00,0x08,0x15,0x02,0x00,0x00,0x00}, // '~'
};

// Decode one UTF-8 codepoint and advance index
static uint32_t nextUtf8(const std::string& s, size_t& i) {
    unsigned char c = static_cast<unsigned char>(s[i]);
    if (c < 0x80) {
        ++i;
        return c;
    }
    if ((c & 0xE0) == 0xC0 && i + 1 < s.size()) {
        uint32_t cp = ((c & 0x1Fu) << 6) | (static_cast<unsigned char>(s[i + 1]) & 0x3Fu);
        i += 2;
        return cp;
    }
    if ((c & 0xF0) == 0xE0 && i + 2 < s.size()) {
        uint32_t cp = ((c & 0x0Fu) << 12)
                    | ((static_cast<unsigned char>(s[i + 1]) & 0x3Fu) << 6)
                    | (static_cast<unsigned char>(s[i + 2]) & 0x3Fu);
        i += 3;
        return cp;
    }
    if ((c & 0xF8) == 0xF0 && i + 3 < s.size()) {
        i += 4;
        return '?';
    }
    ++i;
    return '?';
}

// Map Unicode codepoint -> base ASCII char + diacritic accent code (or special glyph)
// Accent codes: 0=none, 1=acute (´), 2=grave (`), 3=circumflex (^), 4=diaeresis (¨), 5=cedilla (¸)
struct GlyphSpec {
    char base;
    uint8_t accent;
    bool upperAccent; // place accent 2px above row 0 for capital letters
    uint8_t special;  // 1='«', 2='»', 3='œ', 4='Œ'
};

static GlyphSpec mapCodepoint(uint32_t cp) {
    if (cp >= 32 && cp <= 126) return {static_cast<char>(cp), 0, false, 0};
    switch (cp) {
        case 0x00E9: return {'e', 1, false, 0}; // é
        case 0x00E8: return {'e', 2, false, 0}; // è
        case 0x00EA: return {'e', 3, false, 0}; // ê
        case 0x00EB: return {'e', 4, false, 0}; // ë
        case 0x00E0: return {'a', 2, false, 0}; // à
        case 0x00E2: return {'a', 3, false, 0}; // â
        case 0x00E4: return {'a', 4, false, 0}; // ä
        case 0x00E7: return {'c', 5, false, 0}; // ç
        case 0x00EE: return {'i', 3, false, 0}; // î
        case 0x00EF: return {'i', 4, false, 0}; // ï
        case 0x00F4: return {'o', 3, false, 0}; // ô
        case 0x00F6: return {'o', 4, false, 0}; // ö
        case 0x00F9: return {'u', 2, false, 0}; // ù
        case 0x00FB: return {'u', 3, false, 0}; // û
        case 0x00FC: return {'u', 4, false, 0}; // ü
        case 0x00C9: return {'E', 1, true,  0}; // É
        case 0x00C8: return {'E', 2, true,  0}; // È
        case 0x00CA: return {'E', 3, true,  0}; // Ê
        case 0x00CB: return {'E', 4, true,  0}; // Ë
        case 0x00C0: return {'A', 2, true,  0}; // À
        case 0x00C2: return {'A', 3, true,  0}; // Â
        case 0x00C4: return {'A', 4, true,  0}; // Ä
        case 0x00C7: return {'C', 5, true,  0}; // Ç
        case 0x00CE: return {'I', 3, true,  0}; // Î
        case 0x00CF: return {'I', 4, true,  0}; // Ï
        case 0x00D4: return {'O', 3, true,  0}; // Ô
        case 0x00D6: return {'O', 4, true,  0}; // Ö
        case 0x00D9: return {'U', 2, true,  0}; // Ù
        case 0x00DB: return {'U', 3, true,  0}; // Û
        case 0x00DC: return {'U', 4, true,  0}; // Ü
        case 0x00AB: return {' ', 0, false, 1}; // «
        case 0x00BB: return {' ', 0, false, 2}; // »
        case 0x0153: return {' ', 0, false, 3}; // œ
        case 0x0152: return {' ', 0, false, 4}; // Œ
        case 0x2019:
        case 0x2018: return {'\'', 0, false, 0}; // curly apostrophe
        case 0x2013:
        case 0x2014: return {'-', 0, false, 0};  // en/em dash
        case 0x00A0: return {' ', 0, false, 0};  // nbsp
        default:     return {'?', 0, false, 0};
    }
}

static int codepointAdvance(uint32_t cp) {
    GlyphSpec g = mapCodepoint(cp);
    if (g.special == 3 || g.special == 4) return 7; // œ / Œ
    if (g.special == 1 || g.special == 2) return 6; // « / »
    switch (g.base) {
        case ' ': return 4;
        case 'i': case 'l': case '!': case '.': case ',': case ':': case ';': case '\'': case '|':
            return (g.accent != 0) ? 5 : 4;
        case 'I': case 't': case 'f': case 'r': case 'j': case '(': case ')':
            return 5;
        default:
            return 6;
    }
}

static void drawCodepointRaw(SDL_Renderer* r, int x, int y, uint32_t cp, int scale) {
    GlyphSpec g = mapCodepoint(cp);

    auto plot = [&](int cx, int cy) {
        SDL_Rect rc{x + cx * scale, y + cy * scale, scale, scale};
        SDL_RenderFillRect(r, &rc);
    };

    if (g.special == 1) { // «
        static const uint8_t G_LAQ[7] = {0x00,0x00,0x09,0x12,0x09,0x00,0x00};
        for (int row = 0; row < 7; ++row)
            for (int col = 0; col < 5; ++col)
                if (G_LAQ[row] & (1 << (4 - col))) plot(col, row);
        return;
    }
    if (g.special == 2) { // »
        static const uint8_t G_RAQ[7] = {0x00,0x00,0x12,0x09,0x12,0x00,0x00};
        for (int row = 0; row < 7; ++row)
            for (int col = 0; col < 5; ++col)
                if (G_RAQ[row] & (1 << (4 - col))) plot(col, row);
        return;
    }
    if (g.special == 3) { // œ (6px wide)
        static const uint8_t G_OE[7] = {0x00,0x00,0x1E,0x25,0x27,0x24,0x1E};
        for (int row = 0; row < 7; ++row)
            for (int col = 0; col < 6; ++col)
                if (G_OE[row] & (1 << (5 - col))) plot(col, row);
        return;
    }
    if (g.special == 4) { // Œ (6px wide)
        static const uint8_t G_UOE[7] = {0x1F,0x24,0x24,0x27,0x24,0x24,0x1F};
        for (int row = 0; row < 7; ++row)
            for (int col = 0; col < 6; ++col)
                if (G_UOE[row] & (1 << (5 - col))) plot(col, row);
        return;
    }

    int idx = static_cast<unsigned char>(g.base) - 32;
    if (idx < 0 || idx >= 95) return;
    const uint8_t* glyph = FONT_5X7[idx];

    for (int row = 0; row < 7; ++row) {
        // For accented lowercase 'i' (î, ï), omit the built-in dot at row 0!
        if (g.base == 'i' && g.accent != 0 && row == 0) continue;
        uint8_t bits = glyph[row];
        for (int col = 0; col < 5; ++col) {
            if (bits & (1 << (4 - col))) plot(col, row);
        }
    }

    // Crisp diacritic overlays!
    if (g.accent == 1) { // acute ´
        int ay = g.upperAccent ? -2 : 0;
        plot(3, ay);
        plot(2, ay + 1);
    } else if (g.accent == 2) { // grave `
        int ay = g.upperAccent ? -2 : 0;
        plot(1, ay);
        plot(2, ay + 1);
    } else if (g.accent == 3) { // circumflex ^
        int ay = g.upperAccent ? -2 : 0;
        plot(2, ay);
        plot(1, ay + 1);
        plot(3, ay + 1);
    } else if (g.accent == 4) { // diaeresis ¨
        int ay = g.upperAccent ? -2 : 0;
        plot(1, ay);
        plot(3, ay);
    } else if (g.accent == 5) { // cedilla ¸
        plot(2, 7);
        plot(1, 8);
    }
}

void PixelFont::drawCharRaw(SDL_Renderer* r, int x, int y, char c, int scale) {
    drawCodepointRaw(r, x, y, static_cast<unsigned char>(c), scale);
}

int PixelFont::measureWidth(const std::string& text, int scale) {
    int w = 0;
    size_t i = 0;
    while (i < text.size()) {
        uint32_t cp = nextUtf8(text, i);
        w += codepointAdvance(cp) * scale;
    }
    return w > 0 ? w - scale : 0;
}

std::vector<std::string> PixelFont::wrapText(const std::string& text, int maxWidthPx, int scale) {
    std::vector<std::string> lines;
    std::istringstream iss(text);
    std::string word, current;
    while (iss >> word) {
        std::string candidate = current.empty() ? word : (current + " " + word);
        if (!current.empty() && measureWidth(candidate, scale) > maxWidthPx) {
            lines.push_back(current);
            current = word;
        } else {
            current = candidate;
        }
    }
    if (!current.empty()) lines.push_back(current);
    if (lines.empty()) lines.push_back("");
    return lines;
}

void PixelFont::drawOutlined(SDL_Renderer* r, int x, int y, const std::string& text,
                             Color col, int scale, bool centered) {
    if (centered) {
        x -= measureWidth(text, scale) / 2;
    }
    static const int offsets[8][2] = {
        {-1, 0}, {1, 0}, {0, -1}, {0, 1},
        {-1,-1}, {1,-1}, {-1, 1}, {1, 1}
    };
    SDL_SetRenderDrawColor(r, 12, 8, 22, col.a);
    for (int k = 0; k < 8; ++k) {
        int cx = x + offsets[k][0] * scale;
        int cy = y + offsets[k][1] * scale;
        size_t i = 0;
        while (i < text.size()) {
            uint32_t cp = nextUtf8(text, i);
            drawCodepointRaw(r, cx, cy, cp, scale);
            cx += codepointAdvance(cp) * scale;
        }
    }
    SDL_SetRenderDrawColor(r, col.r, col.g, col.b, col.a);
    int cx = x;
    size_t i = 0;
    while (i < text.size()) {
        uint32_t cp = nextUtf8(text, i);
        drawCodepointRaw(r, cx, y, cp, scale);
        cx += codepointAdvance(cp) * scale;
    }
}

void PixelFont::drawShadowed(SDL_Renderer* r, int x, int y, const std::string& text,
                             Color col, int scale, bool centered) {
    if (centered) {
        x -= measureWidth(text, scale) / 2;
    }
    SDL_SetRenderDrawColor(r, 10, 6, 18, col.a);
    int sx = x + scale;
    size_t i = 0;
    while (i < text.size()) {
        uint32_t cp = nextUtf8(text, i);
        drawCodepointRaw(r, sx, y + scale, cp, scale);
        sx += codepointAdvance(cp) * scale;
    }
    SDL_SetRenderDrawColor(r, col.r, col.g, col.b, col.a);
    int cx = x;
    i = 0;
    while (i < text.size()) {
        uint32_t cp = nextUtf8(text, i);
        drawCodepointRaw(r, cx, y, cp, scale);
        cx += codepointAdvance(cp) * scale;
    }
}

void PixelFont::drawSpeechBlock(SDL_Renderer* r, int anchorX, int anchorY,
                                const std::string& text, Color col, int maxWidth) {
    auto lines = wrapText(text, maxWidth, 1);
    int lineH = 11; // extra 1px breathing room for French accents (é, è, ç, É)!
    int blockH = static_cast<int>(lines.size()) * lineH;
    int maxLineW = 0;
    for (const auto& l : lines) {
        maxLineW = std::max(maxLineW, measureWidth(l, 1));
    }

    int cx = std::clamp(anchorX, maxLineW / 2 + 10, VIRTUAL_W - maxLineW / 2 - 10);
    int topY = anchorY - blockH - 8;
    if (topY < 10) topY = 10;
    if (topY + blockH > SCENE_H - 6) topY = SCENE_H - 6 - blockH;

    for (size_t i = 0; i < lines.size(); ++i) {
        drawOutlined(r, cx, topY + static_cast<int>(i) * lineH, lines[i], col, 1, true);
    }
}

} // namespace vc
