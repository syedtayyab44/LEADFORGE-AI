#include <algorithm>
#include <cstdlib>
#include <iostream>

// Args: website email syntax mx phone source contact_page (0 or 1).
int main(int argc, char** argv) {
    if (argc != 8) {
        std::cerr << "usage: scoring website email syntax mx phone source contact_page\n";
        return 2;
    }
    int score = 0;
    const bool website = std::atoi(argv[1]) != 0;
    const bool email = std::atoi(argv[2]) != 0;
    const bool syntax = std::atoi(argv[3]) != 0;
    const bool mx = std::atoi(argv[4]) != 0;
    const bool phone = std::atoi(argv[5]) != 0;
    const bool source = std::atoi(argv[6]) != 0;
    const bool contact = std::atoi(argv[7]) != 0;
    score += website ? 35 : 0;
    score += email && syntax && mx ? 30 : 0;
    score += phone ? 15 : 0;
    score += source ? 10 : 0;
    score += contact ? 10 : 0;
    std::cout << std::clamp(score, 0, 100) << '\n';
    return 0;
}
