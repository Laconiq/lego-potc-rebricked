// Opt-in Port Royal test rig. Only move a verified draw, never replace its material or geometry.
namespace PrintStage {
static std::string selected;
static float pose[4][3];
static bool Command(const std::string &line) {
    if (line == "prop reset") { selected.clear(); return true; }
    if (line.rfind("prop ", 0)) return false;
    std::istringstream input(line.substr(5));
    std::string name;
    float next[4][3];
    if (!(input >> name) || prints.find(name) == prints.end()) return false;
    for (auto &row : next) for (float &f : row)
        if (!(input >> f) || !std::isfinite(f) || fabsf(f) > 100) return false;
    memcpy(pose, next, sizeof pose);
    selected = name;
    return true;
}
struct Move {
    Dev *device = nullptr;
    float saved[8][4];
    Move(Dev *d, const std::string &name) {
        if (selected != name) return;
        float view[4][4], world[8][4] = {};
        if (FAILED(d->GetVertexShaderConstantF(4, view[0], 4)) ||
            FAILED(d->GetVertexShaderConstantF(48, saved[0], 8))) return;
        world[3][3] = 1;
        for (int i = 0; i < 4; i++) {
            for (int j = 0; j < 3; j++) world[i][j] = pose[i][j];
            for (int j = 0; j < 4; j++)
                for (int k = 0; k < 4; k++) world[i+4][j] += world[i][k] * view[k][j];
        }
        if (SUCCEEDED(d->SetVertexShaderConstantF(48, world[0], 8))) device = d;
    }
    ~Move() { if (device) device->SetVertexShaderConstantF(48, saved[0], 8); }
};
}
