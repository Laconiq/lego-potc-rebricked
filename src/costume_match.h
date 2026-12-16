// Une liste par passe et par image. On garde aussi les torses sans motif
// pour ne pas attribuer leurs hanches a un voisin.
#pragma once
#include <cstring>
#include <string>
#include <unordered_map>
#include <vector>

namespace Costumes {
// Un meme torse peut etre porte avec plusieurs pantalons.
struct Wardrobe {
    std::unordered_map<std::string, int> fronts;
    std::vector<std::unordered_map<std::string, int>> colors;
    bool add(const std::string &front, const std::string &leg, int style) {
        auto entry = fronts.emplace(front, (int)colors.size());
        if (entry.second) colors.emplace_back();
        return colors[entry.first->second].emplace(leg, style).second;
    }
    int torso(const std::string &front) const {
        auto it = fronts.find(front);
        return it == fronts.end() ? -1 : it->second;
    }
    int match(int torso, const std::string &leg) const {
        if (torso < 0 || (size_t)torso >= colors.size()) return -1;
        const auto &choices = colors[torso];
        auto it = choices.find(leg);
        return it == choices.end() ? -1 : it->second;
    }
};
struct Pose {
    float m[16];
};
struct Actor {
    Pose pose;
    int torso;
    int style;
};
struct Cast {
    std::vector<Actor> actors;
    void torso(const Pose &pose, int id) {
        for (auto &a : actors) {
            if (memcmp(&a.pose, &pose, sizeof pose)) continue;
            if (a.torso != id) a.torso = a.style = -1;
            return;
        }
        actors.push_back({pose, id, -1});
    }
    Actor *leg(const Pose &pose) {
        for (auto &a : actors)
            if (!memcmp(&a.pose, &pose, sizeof pose) && a.torso >= 0) return &a;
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
        return found ? found->style : -1;
    }
};
}
