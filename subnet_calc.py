with open('subnet.log', 'w') as f:
    for cidr in range(0, 33):
        mask = (0xFFFFFFFF << (32 - cidr)) & 0xFFFFFFFF
        octets = [(mask >> (24 - i * 8)) & 0xFF for i in range(4)]
        binary = '.'.join(f'{octet:08b}' for octet in octets)
        decimal = '.'.join(map(str, octets))
        hosts = 2 ** (32 - cidr) - 2 if cidr < 31 else (1 if cidr == 32 else 2)
        f.write(f"/{cidr:2d} | {decimal:15s} | {binary} | Hosts: {hosts}\n")




# Great question! Let me break down how /23 becomes 255.255.254.0 or 11111111.11111111.11111110.00000000:

# The /23 CIDR notation means:

# Use the first 23 bits for the network portion

# The remaining 9 bits (32 - 23 = 9) are for hosts

# Step-by-step calculation:

# Start with 32 bits total (IPv4 address length)

# Set the first 23 bits to 1 (network bits):

# 11111111.11111111.11111110.00000000
# ^^^^^^^^ ^^^^^^^^ ^^^^^^^^ ^^^^^^^^
# 8 bits   8 bits   7 bits   0 bits = 23 ones total

# Copy
# Convert each 8-bit octet to decimal:

# 11111111 = 128+64+32+16+8+4+2+1 = 255

# 11111111 = 128+64+32+16+8+4+2+1 = 255

# 11111110 = 128+64+32+16+8+4+2+0 = 254

# 00000000 = 0

# Result: 255.255.254.0

# Host calculation:

# 9 bits for hosts = 2^9 = 512 total addresses

# Subtract 2 (network address + broadcast address) = 510 usable hosts

# The key is: CIDR /23 means "fill 23 bits with 1s from left to right, rest are 0s"