#pragma once

#include "types.hpp"
#include <SDL.h>
#include <string>
#include <vector>

namespace vc {

class PixelFont {
public:
    static int measureWidth(const std::string& text, int scale = 1);
    static std::vector<std::string> wrapText(const std::string& text, int maxWidthPx, int scale = 1);

    // Classic LucasArts outlined text (crisp 1px dark outline + foreground)
    static void drawOutlined(SDL_Renderer* r, int x, int y, const std::string& text,
                             Color col, int scale = 1, bool centered = false);

    // Subtle 1px drop-shadow text (ideal for SCUMM verb bar & dialogue choices)
    static void drawShadowed(SDL_Renderer* r, int x, int y, const std::string& text,
                             Color col, int scale = 1, bool centered = false);

    // Draw wrapped centered multi-line LucasArts floating speech above a character
    static void drawSpeechBlock(SDL_Renderer* r, int anchorX, int anchorY,
                                const std::string& text, Color col, int maxWidth = 220);

private:
    static void drawCharRaw(SDL_Renderer* r, int x, int y, char c, int scale);
};

} // namespace vc
