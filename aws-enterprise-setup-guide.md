# AWS Enterprise Multi-Account Setup Guide

## Account Mapping

| Account | Role | Region |
|---|---|---|
| Management | Root / Control Tower | us-east-1 |
| Network | Transit Gateways + NAT | us-east-2 (Ohio) |
| Security | Shared Services (vpc-shared) | us-east-2 (Ohio) |
| Log | Dev workloads (vpc-dev) | ap-south-1 (Mumbai) |

## CIDR Plan

| Account | VPC | CIDR |
|---|---|---|
| Network | vpc-networking | 10.0.0.0/16 |
| Security | vpc-shared | 10.1.0.0/16 |
| Log | vpc-dev | 10.10.0.0/16 |

---

## Phase 0 — Verify Control Tower Baseline

Control Tower → Landing Zone — confirm these exist:
- Log Archive account, Audit account, Security OU, Sandbox OU

---

## Phase 1 — Create OUs

Control Tower → Organization → Create OU

| OU | Parent |
|---|---|
| Infrastructure | Root |
| Workloads | Root |
| Sandbox | Root |

---

## Phase 2 — Create Accounts

Control Tower → Account Factory → Create Account
Use email aliases (`yourname+networking@gmail.com`) per account.

| Account | OU |
|---|---|
| Networking | Infrastructure |
| Shared-Services | Infrastructure |
| Dev | Workloads |
| Stage | Workloads |
| Prod | Workloads |
| Sandbox | Sandbox |

> Each account takes ~15-20 mins to provision.

---

## Phase 3 — IAM Identity Center (SSO)

### Enable
IAM Identity Center → Enable (Control Tower may already do this)

### Groups
| Group |
|---|
| Admin |
| Developer |
| ReadOnly |
| NetworkAdmin |
| SecurityAudit |

### Permission Sets
IAM Identity Center → Permission Sets → Create permission set

| Permission Set | Policy |
|---|---|
| AdministratorAccess | AdministratorAccess |
| DeveloperAccess | PowerUserAccess |
| ReadOnlyAccess | ReadOnlyAccess |
| NetworkAdminAccess | AmazonVPCFullAccess |
| SecurityAuditAccess | SecurityAudit |

### Account Assignments
IAM Identity Center → AWS Accounts → select account → Assign users or groups

| Account | Group | Permission Set |
|---|---|---|
| All | Admin | AdministratorAccess |
| Dev, Stage | Developer | DeveloperAccess |
| All | ReadOnly | ReadOnlyAccess |
| Networking | NetworkAdmin | NetworkAdminAccess |
| Audit | SecurityAudit | SecurityAuditAccess |

---

## Phase 4 — Create VPCs

VPC → Create VPC → **VPC and more**

| Account | Name | CIDR | AZs | Public | Private | NAT |
|---|---|---|---|---|---|---|
| Network (Ohio) | vpc-networking | 10.0.0.0/16 | 1+ | 1+ | 1+ | None |
| Security (Ohio) | vpc-shared | 10.1.0.0/16 | 1+ | 1+ | 1+ | None |
| Log (Mumbai) | vpc-dev | 10.10.0.0/16 | 1+ | 1+ | 1+ | None |

Enable DNS hostnames and DNS resolution on all VPCs.

---

## Phase 5 — Enable RAM Org Sharing

**Management account:**
Resource Access Manager → Settings → **Enable sharing with AWS Organizations** → Save

> Without this, accounts are treated as external and require manual share acceptance.

---

## Phase 6 — Create Transit Gateways

TGW is regional — one per region.

**Network Account → Ohio:** VPC → Transit Gateways → Create

| Field | tgw-ohio | tgw-mumbai |
|---|---|---|
| Region | us-east-2 | ap-south-1 |
| ASN | 64512 | 64513 |
| Default RT association | **Disable** | **Disable** |
| Default RT propagation | **Disable** | **Disable** |
| DNS / VPN ECMP | Enable | Enable |

> ASN must be unique per TGW. Disabling default RT gives manual routing control.

---

## Phase 7 — Share TGWs via RAM

**Network Account:**

| RAM Share | Resource | Principal |
|---|---|---|
| tgw-share-ohio (Ohio) | tgw-ohio | Security account ID |
| tgw-share-mumbai (Mumbai) | tgw-mumbai | Log account ID |

Verify in each account: RAM → Shared with me → status **Associated**

---

## Phase 8 — Attach VPCs to TGWs

VPC → Transit Gateway Attachments → Create (Attachment type: VPC)
Use **private subnets only**.

| Attachment | Account | Region | TGW |
|---|---|---|---|
| attach-networking | Network | Ohio | tgw-ohio |
| attach-shared | Security | Ohio | tgw-ohio |
| attach-dev | Log | Mumbai | tgw-mumbai |

**Accept pending attachments (Network Account):**
- Ohio: accept attach-shared
- Mumbai: accept attach-dev

> Attachments from other accounts require acceptance by the TGW owner (Network account).

---

## Phase 9 — TGW Peering (Cross-Region)

**Network Account → Ohio:** VPC → Transit Gateway Attachments → Create

| Field | Value |
|---|---|
| Attachment type | Peering Connection |
| Name | tgw-peer-ohio-mumbai |
| Local TGW | tgw-ohio |
| Account | My account |
| Region | ap-south-1 |
| Remote TGW | tgw-mumbai ID |

**Accept (Network Account → Mumbai):**
VPC → Transit Gateway Attachments → tgw-peer-ohio-mumbai → Actions → Accept

---

## Phase 10 — TGW Route Tables

### Create
| Name | TGW | Region |
|---|---|---|
| rt-ohio | tgw-ohio | Ohio |
| rt-mumbai | tgw-mumbai | Mumbai |

### Associations

**rt-ohio:** attach-networking, attach-shared, tgw-peer-ohio-mumbai

**rt-mumbai:** attach-dev, tgw-peer-ohio-mumbai

### Propagations

**rt-ohio:** attach-networking (adds 10.0.0.0/16), attach-shared (adds 10.1.0.0/16)

**rt-mumbai:** attach-dev (adds 10.10.0.0/16)

### Static Routes

**rt-ohio:**
| CIDR | Attachment |
|---|---|
| 10.10.0.0/16 | tgw-peer-ohio-mumbai |
| 0.0.0.0/0 | attach-networking |

**rt-mumbai:**
| CIDR | Attachment |
|---|---|
| 10.0.0.0/16 | tgw-peer-ohio-mumbai |
| 10.1.0.0/16 | tgw-peer-ohio-mumbai |
| 0.0.0.0/0 | tgw-peer-ohio-mumbai |

> The 0.0.0.0/0 routes send internet-bound traffic toward the centralized NAT in vpc-networking.

---

## Phase 11 — Centralized NAT Gateway

All internet egress from spoke VPCs flows through a single NAT in the networking account.

```
Spoke VPC → TGW → vpc-networking private subnet → NAT (public subnet) → IGW → Internet
```

### Create NAT Gateway (Network Account, Ohio)

VPC → NAT Gateways → Create NAT Gateway

| Field | Value |
|---|---|
| Name | nat-central |
| Subnet | vpc-networking **public** subnet |
| Connectivity | Public |
| Elastic IP | Allocate new |

Wait for state: **Available**

### vpc-networking Private Route Table
VPC → Route Tables → vpc-networking-rtb-private → Edit routes

| Destination | Target |
|---|---|
| 0.0.0.0/0 | nat-central |
| 10.0.0.0/8 | tgw-ohio |

### vpc-networking Public Route Table ← CRITICAL
VPC → Route Tables → vpc-networking-rtb-public → Edit routes

| Destination | Target |
|---|---|
| 0.0.0.0/0 | Internet Gateway |
| 10.0.0.0/8 | tgw-ohio |

> The 10.0.0.0/8 route on the public subnet is required for return traffic. Without it,
> internet responses arrive at NAT but have no route back to spoke VPCs and are dropped.

---

## Phase 12 — VPC Route Tables (Spoke Accounts)

Add to each private route table:

| Account | Private RT | Destination | Target |
|---|---|---|---|
| Security (Ohio) | vpc-shared-rtb-private | 0.0.0.0/0 | tgw-ohio |
| Security (Ohio) | vpc-shared-rtb-private | 10.0.0.0/8 | tgw-ohio |
| Log (Mumbai) | vpc-dev-rtb-private | 0.0.0.0/0 | tgw-mumbai |
| Log (Mumbai) | vpc-dev-rtb-private | 10.0.0.0/8 | tgw-mumbai |

> Always update the **private** route table for the subnet your EC2 is in.
> Verify the subnet is explicitly associated with that route table.

---

## Phase 13 — SSM Session Manager

Enables console access to private instances without bastion hosts or public IPs.
Requires an IAM role and 3 VPC endpoints per VPC.

### IAM Role (Security + Log accounts)
IAM → Roles → Create Role

| Field | Value |
|---|---|
| Trusted entity | AWS Service → EC2 |
| Policy | AmazonSSMManagedInstanceCore |
| Name | ec2-ssm-role |

### VPC Endpoints

Create type **AWS Services** in each VPC. All 3 are required:

| Endpoint | Purpose |
|---|---|
| ssm | Agent registration |
| ssmmessages | Session Manager tunnel |
| ec2messages | Command delivery |

**Security Account → Ohio (vpc-shared):**

| Service | Subnets | SG |
|---|---|---|
| com.amazonaws.us-east-2.ssm | private | sg-shared |
| com.amazonaws.us-east-2.ssmmessages | private | sg-shared |
| com.amazonaws.us-east-2.ec2messages | private | sg-shared |

**Log Account → Mumbai (vpc-dev):**

| Service | Subnets | SG |
|---|---|---|
| com.amazonaws.ap-south-1.ssm | private | sg-dev |
| com.amazonaws.ap-south-1.ssmmessages | private | sg-dev |
| com.amazonaws.ap-south-1.ec2messages | private | sg-dev |

---

## Phase 14 — Launch EC2 Test Instances

EC2 → Launch Instance

| Field | ec2-shared | ec2-dev |
|---|---|---|
| Account | Security | Log |
| Region | Ohio | Mumbai |
| AMI | Amazon Linux 2023 | Amazon Linux 2023 |
| Type | t2.micro | t2.micro |
| VPC | vpc-shared | vpc-dev |
| Subnet | private | private |
| Public IP | Disable | Disable |
| IAM role | ec2-ssm-role | ec2-ssm-role |
| Security group | sg-shared | sg-dev |

### Security Group Rules (both)

| Type | Port | Source |
|---|---|---|
| All ICMP - IPv4 | All | 10.0.0.0/8 |
| HTTPS | 443 | 10.0.0.0/8 |
| SSH | 22 | 10.0.0.0/8 |

---

## Phase 15 — Connectivity Tests

Connect: EC2 → select instance → Connect → **Session Manager**

### Cross-Region Ping (ec2-shared → ec2-dev)
```bash
ping 10.10.x.x    # private IP of ec2-dev (Mumbai)
```
Expected: `64 bytes from 10.10.x.x: icmp_seq=1 ttl=62 time=224 ms`

### Internet via Centralized NAT
```bash
curl ifconfig.me
```
Expected: Elastic IP of nat-central — same IP from both instances confirms centralized egress.

```bash
sudo apt update -o Acquire::ForceIPv4=true
```
> Use `-o Acquire::ForceIPv4=true` on Ubuntu — NAT gateway is IPv4 only and Ubuntu defaults to IPv6.

---

## Phase 16 — AWS Config Rule: Require Cost Center Tag

Detects EC2 instances deployed without a CostCenter tag (reactive).

Config → Rules → Add rule → search **required-tags**

| Field | Value |
|---|---|
| Rule name | require-cost-center-tag |
| tag1Key | CostCenter |
| tag1Value | leave blank (any value accepted) |
| Resource scope | AWS::EC2::Instance |

Non-compliant instances appear under: Config → Rules → require-cost-center-tag → Resources in scope

---

## Phase 17 — SCPs

### SCP 1 — Deny EC2 Without CostCenter Tag (Preventive)
Attach to: **Workloads OU**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyEC2WithoutCostCenterTag",
      "Effect": "Deny",
      "Action": "ec2:RunInstances",
      "Resource": "arn:aws:ec2:*:*:instance/*",
      "Condition": {
        "Null": {
          "aws:RequestTag/CostCenter": "true"
        }
      }
    }
  ]
}
```

**Test:** Launch EC2 without tag → Access Denied. Launch with `CostCenter=engineering` → succeeds.

### SCP 2 — Deny Disabling CloudTrail
Attach to: **Root**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyDisableCloudTrail",
      "Effect": "Deny",
      "Action": [
        "cloudtrail:DeleteTrail",
        "cloudtrail:StopLogging",
        "cloudtrail:UpdateTrail"
      ],
      "Resource": "*"
    }
  ]
}
```

### SCP 3 — Deny Leaving Organization
Attach to: **Root**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyLeaveOrg",
      "Effect": "Deny",
      "Action": "organizations:LeaveOrganization",
      "Resource": "*"
    }
  ]
}
```

### SCP 4 — Deny Non-Approved Regions (Test SCP)
Attach to: **Workloads OU**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyNonApprovedRegions",
      "Effect": "Deny",
      "Action": "*",
      "Resource": "*",
      "Condition": {
        "StringNotEquals": {
          "aws:RequestedRegion": ["us-east-1", "us-east-2", "ap-south-1"]
        }
      }
    }
  ]
}
```

**Test:** Switch to Dev account → create S3 bucket in eu-west-1 → Access Denied.

---

## Troubleshooting

### SSM Instance Shows "Managed: false"
- Verify all 3 VPC endpoints exist (ssm, ssmmessages, ec2messages)
- Verify security group has inbound TCP 443 from `10.0.0.0/8`
- Verify ec2-ssm-role is attached to the instance

### Cross-Region Ping Fails (100% packet loss)
```bash
# Confirm ICMP is in security group inbound rules on BOTH instances
# Check TGW route tables have correct associations and static routes
# Verify VPC private route table is associated with the correct subnet
```

Check the subnet your EC2 is in is explicitly associated with the private route table:
VPC → Subnets → select subnet → Route table tab → confirm it shows the route table with TGW routes.

### Internet (curl / apt) Not Working Through Centralized NAT
```bash
# Test 1 — is it a routing issue or DNS?
ping 8.8.8.8

# Test 2 — does traffic reach vpc-networking at all?
ping 10.0.0.1

# Test 3 — confirm NAT EIP
curl ifconfig.me

# Test 4 — force IPv4 on apt (NAT is IPv4 only)
sudo apt update -o Acquire::ForceIPv4=true

# Test 5 — verbose curl to isolate connection vs DNS
curl -v --max-time 10 http://8.8.8.8
```

**Most common causes:**

| Symptom | Root Cause | Fix |
|---|---|---|
| curl times out, ping 8.8.8.8 fails | Return route missing on public subnet | Add `10.0.0.0/8 → tgw-ohio` to vpc-networking **public** route table |
| curl times out, ping 10.0.0.1 fails | Subnet not associated with correct route table | VPC → Subnets → verify explicit RT association |
| apt tries IPv6 addresses | Ubuntu prefers IPv6, NAT is IPv4 only | Use `-o Acquire::ForceIPv4=true` |
| NAT gateway deleted/replaced | Old route table still points to deleted NAT | Update `0.0.0.0/0` route in private RT to new NAT ID |
| RAM share shows "External" status | Org-level RAM sharing not enabled | Management account → RAM → Settings → Enable org sharing |
| TGW attachment stays Pending | Created from spoke account, needs owner acceptance | Network account → TGW Attachments → Accept |

---

## Architecture Summary

```
Management Account (Control Tower)
│
├── Infrastructure OU
│   └── Network Account (Ohio)
│       ├── vpc-networking (10.0.0.0/16)
│       │   └── nat-central ──► Internet
│       ├── tgw-ohio ◄──── TGW Peering ────► tgw-mumbai
│       │
│   └── Security Account (Ohio) — Shared Services
│       ├── vpc-shared (10.1.0.0/16)
│       └── ec2-shared
│
└── Workloads OU
    └── Log Account (Mumbai) — Dev
        ├── vpc-dev (10.10.0.0/16)
        └── ec2-dev

Traffic flows:
ec2-shared ◄──224ms──► ec2-dev          (cross-region private ping verified)
ec2-shared ──► NAT (3.137.24.4) ──► Internet  (centralized egress verified)
ec2-dev ──► TGW Peering ──► NAT ──► Internet  (Mumbai egress via Ohio NAT)
```
