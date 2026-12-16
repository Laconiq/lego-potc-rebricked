// Une liste par passe et par image. On garde aussi les torses sans motif
// pour ne pas attribuer leurs hanches a un voisin.
#pragma once
#include <cstring>
#include <vector>

namespace Costumes {
struct Pose {
    float m[16];
};
struct Actor {
    Pose pose;
    int style;
    bool legs;
};
struct Cast {
    std::vector<Actor> actors;
    void torso(const Pose &pose, int style) {
        for (auto &a : actors) {
            if (memcmp(&a.pose, &pose, sizeof pose)) continue;
            if (a.style != style) a.style = -1;
            return;
        }
        actors.push_back({pose, style, false});
    }
    Actor *leg(const Pose &pose) {
        for (auto &a : actors)
            if (!memcmp(&a.pose, &pose, sizeof pose) && a.style >= 0) return &a;
        return nullptr;
    }
    int waist(const float *position) const {
        // La ceinture a sa propre matrice. Son pivot est a environ 0,11
        // au-dessus de celui du torse. Renoncer en cas de superposition.
        const Actor *found = nullptr;
        for (const auto &a : actors) {
            const float *p = a.pose.m + 12;
            float x = position[0]-p[0], y = position[1]-p[1]-.11f, z = position[2]-p[2];
            if (!(x*x + y*y + z*z < .074f*.074f)) continue;
            if (found) return -1;
            found = &a;
        }
        return found && found->legs ? found->style : -1;
    }
};
}
