#pragma once

#include <SDL.h>
#include <cstdint>
#include <string>
#include <vector>

namespace vc {

// Velvet Image (.vimg) format:
//   4 bytes: magic "VIMG"
//   uint16_t width, uint16_t height (little-endian)
//   uint8_t flags (bit 0: RLE encoded RGBA runs)
//   RLE stream: [uint8_t runLen (1..255)][R][G][B][A]
// Zero external dependencies -> works identically on Switch 1 (libnx) and macOS!
struct VImage {
    int width = 0;
    int height = 0;
    std::vector<uint32_t> pixels; // ABGR/RGBA packed matching SDL_PIXELFORMAT_ABGR8888 (R in low byte)
    SDL_Texture* texture = nullptr;

    bool loadFromFile(const std::string& path, SDL_Renderer* renderer);
    void destroy();
};

} // namespace vc
