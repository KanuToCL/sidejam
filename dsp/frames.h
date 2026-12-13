#pragma once

#include <algorithm>
#include <cmath>
#include <vector>

namespace jam {

struct Stereo {
    float l, r;
};

inline Stereo blend(Stereo x, Stereo y, float amount) {
    return {x.l + (y.l - x.l) * amount, x.r + (y.r - x.r) * amount};
}

// Keep decaying feedback out of the denormal range without changing the
// caller's floating-point environment. -400 dBFS is far below audibility.
template<class T>
inline T flush(T value) {
    return std::abs(value) < T(1.e-20) ? T(0) : value;
}

inline int samples(int rate, double ms) {
    return static_cast<int>(std::lround(rate * ms / 1000.0));
}

// An empty ring returns silence. Reset logically discards the old tail in
// constant time, including when a new tap is longer than the previous one.
template<class T>
class Ring {
    std::vector<T> buffer;
    int pos = 0, used = 0;
public:
    explicit Ring(int length) : buffer(length) {}
    int length() const { return static_cast<int>(buffer.size()); }
    void reset() { pos = used = 0; }
    T tap(int delay) const {
        if (used < delay) return {};
        int i = pos - delay;
        return buffer[i < 0 ? i + length() : i];
    }
    void push(T x) {
        buffer[pos] = x;
        if (++pos == length()) pos = 0;
        if (used < length()) ++used;
    }
};

// Setting the same target on every host callback must not restart a ramp.
class Ramp {
    double value = 0, goal = 0, step = 0;
    int left = 0;
public:
    void set(double target, int frames) {
        if (frames == 0) {
            goal = value = target;
            left = 0;
        } else if (target != goal) {
            goal = target;
            left = frames;
            step = (goal - value) / frames;
        }
    }
    double tick() {
        if (left > 0) value = (--left == 0) ? goal : value + step;
        return value;
    }
};

} // namespace jam
