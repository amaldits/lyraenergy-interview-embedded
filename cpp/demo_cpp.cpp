#include <iostream>
#include <cstdint>
#include <array>

// Structure for VehicleSpeed message
struct VehicleSpeedMsg {
    float speedKph;   // Vehicle speed
    uint8_t counter;  // 4-bit counter
};

// Encode function
std::array<uint8_t, 8> encodeVehicleSpeed(const VehicleSpeedMsg& msg) {
    std::array<uint8_t, 8> payload{0};

    // Encode speed (0.01 factor, little-endian, 16 bits)
    uint16_t raw_speed = static_cast<uint16_t>(msg.speedKph / 0.01f);
    payload[0] = raw_speed & 0xFF;
    payload[1] = (raw_speed >> 8) & 0xFF;

    // Encode counter (lower 4 bits of byte 2)
    payload[2] = msg.counter & 0x0F;

    return payload;
}

// Decode function
VehicleSpeedMsg decodeVehicleSpeed(const std::array<uint8_t, 8>& payload) {
    VehicleSpeedMsg msg;

    // Decode speed
    uint16_t raw_speed = payload[0] | (payload[1] << 8);
    msg.speedKph = raw_speed * 0.01f;

    // Decode counter
    msg.counter = payload[2] & 0x0F;

    return msg;
}

// Counter increment function
uint8_t incrementCounter(uint8_t counter) {
    return (counter + 1) & 0x0F; // wrap at 15
}

int main() {
    VehicleSpeedMsg tx{50.0f, 7}; // 50 km/h, counter=7

    // Encode
    auto payload = encodeVehicleSpeed(tx);

    std::cout << "Encoded payload: ";
    for (auto b : payload) {
        printf("%02X ", b);
    }
    std::cout << std::endl;

    // Decode
    auto rx = decodeVehicleSpeed(payload);
    std::cout << "Decoded speed: " << rx.speedKph << " km/h" << std::endl;
    std::cout << "Decoded counter: " << (int)rx.counter << std::endl;

    // Counter rollover demo
    uint8_t c = 15;
    std::cout << "Counter rollover: " << (int)c << " -> " << (int)incrementCounter(c) << std::endl;

    return 0;
}
