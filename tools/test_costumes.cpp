// Test sans jeu des associations entre pieces partagees.
#include "../src/costume_match.h"
#include <cassert>
#include <cstdio>

int main() {
    using namespace Costumes;
    Cast cast;
    Pose will = {}, pintel = {};
    pintel.m[12] = .25f;
    cast.torso(will, 0);
    cast.torso(will, 0); // deux primitives pour la meme impression
    cast.torso(pintel, 1);
    assert(cast.actors.size() == 2);
    assert(cast.leg(will)->style == 0 && cast.leg(pintel)->style == 1);

    // Les hanches attendent les jambes de la bonne couleur.
    float pos[4] = {0, .11f, 0, 1};
    assert(cast.waist(pos) == -1);
    cast.leg(will)->legs = true;
    cast.leg(pintel)->legs = true;
    assert(cast.waist(pos) == 0);
    pos[0] = .24f;
    assert(cast.waist(pos) == 1);
    pos[0] = .12f;
    assert(cast.waist(pos) == -1);

    Pose neighbor = will;
    neighbor.m[12] = .04f;
    cast.torso(neighbor, -1);
    pos[0] = 0;
    assert(cast.waist(pos) == -1);
    assert(!cast.leg(neighbor));
    cast.torso(will, 1);
    assert(!cast.leg(will));
    cast.actors.clear();
    assert(!cast.leg(pintel));
    puts("Costumes OK");
}
