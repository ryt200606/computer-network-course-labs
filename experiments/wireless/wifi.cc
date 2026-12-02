#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/network-module.h"
#include "ns3/wifi-module.h"
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
using namespace ns3;

constexpr uint32_t payloadBytes = 1024;
constexpr uint16_t echoPort = 9;

void Echo(Ptr<Socket> socket) {
    Address source;
    while (auto packet = socket->RecvFrom(source)) socket->SendTo(packet, 0, source);
}

void Receive(Ptr<Socket> socket) {
    while (auto packet = socket->Recv()) {
        uint8_t header[4]{};
        NS_ABORT_MSG_IF(packet->CopyData(header, 4) != 4, "Missing sequence");
        uint32_t seq = (uint32_t(header[0]) << 24) | (uint32_t(header[1]) << 16)
                     | (uint32_t(header[2]) << 8) | uint32_t(header[3]);
        std::cout << "RX," << seq << "," << Simulator::Now().GetMicroSeconds()
                  << "," << packet->GetSize() << "\n";
    }
}

void Transmit(Ptr<Socket> socket, uint32_t seq) {
    std::array<uint8_t, payloadBytes> data{};
    for (uint32_t i = 0; i < 4; ++i) data[i] = uint8_t(seq >> (24 - 8 * i));
    auto packet = Create<Packet>(data.data(), data.size());
    NS_ABORT_MSG_IF(socket->Send(packet) != int(data.size()), "Send failed");
    std::cout << "TX," << seq << "," << Simulator::Now().GetMicroSeconds()
              << "," << packet->GetSize() << "\n";
}

int main(int argc, char** argv) {
    std::string mode = "cold";
    uint32_t count = 5;
    uint32_t rngRun = 1;
    CommandLine cmd;
    cmd.AddValue("mode", "cold, traffic-warm, or arp-only", mode);
    cmd.AddValue("count", "Number of measured packets", count);
    cmd.AddValue("rngRun", "Substream used for all three paired conditions", rngRun);
    cmd.Parse(argc, argv);
    NS_ABORT_MSG_IF(count < 3 || count > 30, "Expected count=3..30");
    NS_ABORT_MSG_IF(mode != "cold" && mode != "traffic-warm" && mode != "arp-only", "Unknown mode");
    RngSeedManager::SetSeed(1);
    RngSeedManager::SetRun(rngRun);
    NodeContainer nodes;
    nodes.Create(3);
    WifiHelper wifi;
    wifi.SetStandard(WIFI_STANDARD_80211n);
    YansWifiPhyHelper phy;
    phy.SetChannel(YansWifiChannelHelper::Default().Create());
    phy.SetPcapDataLinkType(WifiPhyHelper::DLT_IEEE802_11_RADIO);
    WifiMacHelper mac;
    mac.SetType("ns3::AdhocWifiMac");
    auto devices = wifi.Install(phy, mac, nodes);
    MobilityHelper mobility;
    auto positions = CreateObject<ListPositionAllocator>();
    for (int i = 0; i < 3; ++i) positions->Add(Vector(i * 10.0, 0, 0));
    mobility.SetPositionAllocator(positions);
    mobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    mobility.Install(nodes);
    InternetStackHelper stack;
    stack.SetIpv6StackInstall(false);
    stack.Install(nodes);
    Ipv4AddressHelper addressing;
    addressing.SetBase("192.168.1.0", "255.255.255.0");
    auto ip = addressing.Assign(devices);
    if (mode == "arp-only") {
        for (uint32_t i = 0; i < 2; ++i) {
            auto ipv4 = nodes.Get(i)->GetObject<Ipv4L3Protocol>();
            auto cache = ipv4->GetInterface(ipv4->GetInterfaceForDevice(devices.Get(i)))->GetArpCache();
            cache->Add(ip.GetAddress(1-i))->MarkAlive(devices.Get(1-i)->GetAddress());
        }
    }
    auto factory = UdpSocketFactory::GetTypeId();
    auto server = Socket::CreateSocket(nodes.Get(1), factory);
    server->Bind(InetSocketAddress(ip.GetAddress(1), echoPort));
    server->SetRecvCallback(MakeCallback(&Echo));
    auto client = Socket::CreateSocket(nodes.Get(0), factory);
    client->Bind();
    client->Connect(InetSocketAddress(ip.GetAddress(1), echoPort));
    client->SetRecvCallback(MakeCallback(&Receive));
    Ptr<Socket> warmServer, warmClient;
    if (mode == "traffic-warm") {
        warmServer = Socket::CreateSocket(nodes.Get(1), factory);
        warmServer->Bind(InetSocketAddress(ip.GetAddress(1), 9001));
        warmServer->SetRecvCallback(MakeCallback(&Echo));
        warmClient = Socket::CreateSocket(nodes.Get(0), factory);
        warmClient->Connect(InetSocketAddress(ip.GetAddress(1), 9001));
        Simulator::Schedule(Seconds(.5), [warmClient] { warmClient->Send(Create<Packet>(64)); });
    }
    for (uint32_t i = 0; i < count; ++i) Simulator::Schedule(Seconds(2 + i), &Transmit, client, i);
    phy.EnablePcapAll("wifi", true);
    Simulator::Stop(Seconds(3 + count));
    Simulator::Run();
    Simulator::Destroy();
    return 0;
}
