"""Reduce TShark fields to application sequence IDs while retaining pcap frame references."""
import csv
import sys
reader = csv.reader(sys.stdin,delimiter="\t")
writer = csv.writer(sys.stdout,delimiter="\t",lineterminator="\n")
writer.writerow(("frame","seconds","arp","src","sport","dport","udp_length","sequence"))
for row in reader:
    raw = row[-1].replace(":","")
    seq = int(raw[:8],16) if "9" in row[4:6] and len(raw)>=8 else ""
    writer.writerow([*row[:-1],seq])
