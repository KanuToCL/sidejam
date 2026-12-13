#pragma once

#include "frames.h"
#include <array>

namespace jam {

// Lossless input diffusion: H(z) = (z^-N - a) / (1 - a z^-N).
class Diffuser {
    Ring<float> line;
public:
    Diffuser(int rate, double ms) : line(samples(rate, ms)) {}
    void reset() { line.reset(); }
    float run(float x, float a) {
        float y = line.tap(line.length()) - a * x;
        line.push(flush(x + a * y));
        return y;
    }
};

class Branch {
    Ring<float> line;
    float low = 0;
    Ramp feedback, level;
public:
    Branch(int rate, double ms) : line(samples(rate, ms)) {}
    void reset() { low = 0; line.reset(); }
    void decay(double seconds, int rate, int ramp) {
        double g = std::pow(.001, line.length() / (rate * seconds));
        feedback.set(g, ramp);
        level.set(std::sqrt(1. - g * g), ramp);
    }
    float read(float& returned, float damping) {
        float x = line.tap(line.length());
        low = flush(x + damping * (low - x));
        returned = low * static_cast<float>(feedback.tick());
        return x * static_cast<float>(level.tick());
    }
    void write(float value) { line.push(flush(value)); }
};

using Bus = std::array<float, 8>;
constexpr float norm8 = 0.35355339059327376f;

// The three butterfly stages together have gain sqrt(8). Normalize exactly
// once before writing the loop; only the per-path poles attenuate the return.
inline void scatter(Bus& v) {
    for (int step = 1; step <= 4; step *= 2) {
        for (int i = 0; i < 8; i += 2 * step) {
            for (int j = i; j < i + step; ++j) {
                float a = v[j], b = v[j + step];
                v[j] = a + b;
                v[j + step] = a - b;
            }
        }
    }
}

class Space {
    const int rate;
    const bool plate;
    const float damping;
    std::array<Diffuser, 8> diffuse;
    std::array<Branch, 8> lines;
    float decay = 0;
public:
    Space(int fs, bool bright)
        : rate(fs), plate(bright),
          damping(static_cast<float>(std::exp(-6.28318530718 * (bright ? 9700 : 5100) / fs))),
          diffuse{{{fs, 1.53}, {fs, 1.89}, {fs, 3.71}, {fs, 3.17},
                   {fs, 5.57}, {fs, 4.93}, {fs, 8.19}, {fs, 9.43}}},
          lines{{{fs, bright ? 15.79 : 12.77}, {fs, bright ? 18.17 : 14.53},
                 {fs, bright ? 20.41 : 18.86}, {fs, bright ? 23.19 : 20.87},
                 {fs, bright ? 25.11 : 23.61}, {fs, bright ? 27.47 : 25.79},
                 {fs, bright ? 29.89 : 28.33}, {fs, bright ? 31.43 : 30.23}}} {}

    void reset() {
        if (decay == 0) return;
        for (auto& d : diffuse) d.reset();
        for (auto& l : lines) l.reset();
        decay = 0;
    }
    void setup(float seconds) {
        if (seconds == decay) return;
        int frames = decay == 0 ? 0 : samples(rate, 15);
        for (auto& l : lines) l.decay(seconds, rate, frames);
        decay = seconds;
    }
    Stereo run(Stereo x) {
        for (int i = 0; i < (plate ? 8 : 4); i += 2) {
            x.l = diffuse[i].run(x.l, plate ? .66f : .52f);
            x.r = diffuse[i + 1].run(x.r, plate ? .66f : .52f);
        }
        Bus v, taps;
        for (int i = 0; i < 8; ++i) taps[i] = lines[i].read(v[i], damping);
        scatter(v);
        const Bus send{x.l, -x.r, -x.l, x.r, -x.l, -x.r, x.l, x.r};
        for (int i = 0; i < 8; ++i) lines[i].write(norm8 * v[i] + .5f * send[i]);
        const auto& t = taps;
        return {
            .5f * (t[0] + t[1] + t[2] - t[3] - t[4] + t[5] - t[6] - t[7]),
            .5f * (t[0] - t[1] - t[2] + t[3] - t[4] + t[5] + t[6] - t[7])
        };
    }
};

class Reverb {
    Space room, plate;
    Ramp mode, mix;
    const int ramp;
    bool active = false;
public:
    explicit Reverb(int rate)
        : room(rate, false), plate(rate, true), ramp(samples(rate, 40)) {}
    void setup(bool bright, float seconds, float wet) {
        if (wet == 0) {
            room.reset();
            plate.reset();
            active = false;
            return;
        }
        room.setup(seconds);
        plate.setup(seconds);
        mode.set(bright ? 1 : 0, active ? ramp : 0);
        mix.set(wet, active ? ramp : 0);
        active = true;
    }
    Stereo run(Stereo x) {
        if (!active) return x;
        // Warm both algorithms for an uninterrupted room/plate crossfade.
        Stereo wet = blend(room.run(x), plate.run(x), static_cast<float>(mode.tick()));
        return blend(x, wet, static_cast<float>(mix.tick()));
    }
};

} // namespace jam
