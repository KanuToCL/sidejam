// Sidejam: C ABI, one state per stream. See README.md for parameters.
#include "insert.h"
#include "reverb.h"

namespace {
struct Rack {
    const int rate;
    jam::Bell eq;
    jam::Echo echo;
    jam::Reverb reverb;

    explicit Rack(int fs) : rate(fs), echo(fs), reverb(fs) {}

    bool setup(const float* p) {
        auto param = [p](int i, float lo, float hi) {
            return std::isfinite(p[i]) ? std::clamp(p[i], lo, hi) : std::max(lo, 0.f);
        };
        float gain = param(1, -12, 12);
        float delayMix = param(5, 0, .6f);
        float reverbMix = param(9, 0, .6f);
        eq.setup(rate, param(0, 40, 16000), gain, param(2, .3f, 8));
        echo.setup(jam::samples(rate, param(3, 40, 1500)), param(4, 0, .85f),
                   delayMix, param(6, 0, 1) >= .5f);
        reverb.setup(param(7, 0, 1) >= .5f, param(8, .3f, 6), reverbMix);
        return gain != 0 || delayMix != 0 || reverbMix != 0;
    }
};
} // namespace

extern "C" __declspec(dllexport) void* fx_create(int sample_rate) {
    if (sample_rate < 32000 || sample_rate > 192000) return nullptr;
    try { return new Rack(sample_rate); }
    catch (...) { return nullptr; }
}

extern "C" __declspec(dllexport) void fx_destroy(void* state) {
    delete static_cast<Rack*>(state);
}

extern "C" __declspec(dllexport) void fx_process(
    void* state, float* interleaved, int frames, const float* params) {
    if (!state || !interleaved || !params || frames <= 0) return;
    auto& rack = *static_cast<Rack*>(state);
    if (!rack.setup(params)) return;
    for (int i = 0; i < frames; ++i, interleaved += 2) {
        jam::Stereo x{interleaved[0], interleaved[1]};
        x = rack.reverb.run(rack.echo.run(rack.eq.run(x)));
        interleaved[0] = x.l;
        interleaved[1] = x.r;
    }
}
