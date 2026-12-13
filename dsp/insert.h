#pragma once

#include "frames.h"

namespace jam {

// Topology-preserving state-variable peaking filter. Positive integrator
// gain and damping are interpolated, not the poles of a biquad.
class Bell {
    struct State {
        double s1 = 0, s2 = 0;
        float run(double x, double g, double a, double gain) {
            const double b = a * (s1 + g * (x - s2));
            const double low = s2 + g * b;
            s1 = flush(2 * b - s1);
            s2 = flush(2 * low - s2);
            return static_cast<float>(x + gain * b);
        }
    } l, r;
    Ramp integrator, damping, boost;
    bool active = false;
public:
    void setup(int rate, double hz, double db, double q) {
        int ramp = active ? samples(rate, 15) : 0;
        active = db != 0;
        if (!active) {
            l = r = {};
            return;
        }
        double A = std::pow(10., db / 40.);
        // Stay strictly below Nyquist at the minimum supported device rate.
        integrator.set(std::tan(3.141592653589793 * std::min(hz / rate, .49)), ramp);
        damping.set(1. / (q * A), ramp);
        boost.set((A - 1. / A) / q, ramp);
    }
    Stereo run(Stereo x) {
        if (!active) return x;
        double g = integrator.tick(), k = damping.tick(), m = boost.tick();
        double a = 1. / (1. + g * (g + k));
        return {l.run(x.l, g, a, m), r.run(x.r, g, a, m)};
    }
};

class Echo {
    Ring<Stereo> line;
    int wanted = 0, current = 0, next = 0, fading = 0;
    const int ramp;
    Ramp feedback, mix, ping;
    bool active = false;

    Stereo read() {
        if (!fading && wanted != current) {
            next = wanted;
            fading = ramp;
        }
        auto wet = line.tap(current);
        if (fading) {
            --fading;
            float t = 1.f - static_cast<float>(fading) / ramp;
            wet = blend(wet, line.tap(next), t);
            if (!fading) current = next;
        }
        return wet;
    }
public:
    explicit Echo(int rate) : line(samples(rate, 1500)), ramp(samples(rate, 15)) {}
    void setup(int time, float fb, float wet, bool bounce) {
        if (wet == 0) {
            active = false;
            line.reset();
            return;
        }
        wanted = time;
        if (!active) {
            current = time;
            fading = 0;
        }
        feedback.set(fb, active ? ramp : 0);
        ping.set(bounce ? 1 : 0, active ? ramp : 0);
        mix.set(wet, active ? ramp : 0);
        active = true;
    }
    Stereo run(Stereo x) {
        if (!active) return x;
        Stereo wet = read();
        float p = static_cast<float>(ping.tick());
        float f = static_cast<float>(feedback.tick());
        // Ping-pong sends mono to the left, then crosses the feedback path.
        Stereo send = blend(x, {0.5f * (x.l + x.r), 0.f}, p);
        Stereo echo = blend(wet, {wet.r, wet.l}, p);
        line.push({flush(send.l + f * echo.l), flush(send.r + f * echo.r)});
        return blend(x, wet, static_cast<float>(mix.tick()));
    }
};

} // namespace jam
