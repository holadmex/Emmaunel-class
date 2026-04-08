# AWS Enterprise Setup — Cleanup Guide

## Overview

This guide tears down everything created in the enterprise setup guide.
Always clean up in reverse order — dependencies must be removed before the resources
they depend on.

> WARNING: These steps are irreversible. Confirm you no longer need any resource before deleting.

---

## Cleanup Order

```
1. EC2 Instances
2. SSM VPC Endpoints
3. Security Groups
4. VPC Route Table entries
5. TGW Peering
6. TGW VPC Attachments
7. TGW Route Tables
8. Transit Gateways
9. RAM Resource Shares
10. VPCs
11. IAM Roles
12. SCPs (detach then delete)
13. Config Rules
14. IAM Identity Center assignments
```

---

## Step 1 — Terminate EC2 Instances

### ec2-shared (Security Account, Ohio us-east-2)

Console: EC2 → Instances → select ec2-shared → Instance state → **Terminate instance**

### ec2-dev (Log Account, Mumbai ap-south-1)

Console: EC2 → Instances → select ec2-dev → Instance state → **Terminate instance**

Wait for both to show state: **Terminated**

---

## Step 2 — Delete SSM VPC Endpoints

### Security Account (Ohio us-east-2)

Console: VPC → Endpoints → filter by vpc-shared → select all 3:
- ep-ssm
- ep-ssmmessages
- ep-ec2messages

Actions → **Delete VPC endpoints** → confirm

### Log Account (Mumbai ap-south-1)

Console: VPC → Endpoints → filter by vpc-dev → select all 3:
- ep-ssm
- ep-ssmmessages
- ep-ec2messages

Actions → **Delete VPC endpoints** → confirm

---

## Step 3 — Delete Security Groups

### sg-shared (Security Account, Ohio)

Console: EC2 → Security Groups → select sg-shared → Actions → **Delete security groups**

### sg-dev (Log Account, Mumbai)

Console: EC2 → Security Groups → select sg-dev → Actions → **Delete security groups**

---

## Step 4 — Remove VPC Route Table Entries

Remove the TGW routes added to private route tables.

### vpc-shared private route table (Security Account, Ohio)

Console: VPC → Route Tables → select private route table of vpc-shared → Routes tab
→ Edit routes → delete the `10.0.0.0/8 → tgw-ohio` entry → Save

### vpc-networking private route table (Network Account, Ohio)

Same: delete `10.0.0.0/8 → tgw-ohio` entry

### vpc-dev private route table (Log Account, Mumbai)

Same: delete `10.0.0.0/8 → tgw-mumbai` entry

---

## Step 5 — Delete TGW Peering

### Delete peering attachment (Network Account, Ohio us-east-2)

Console: VPC → Transit Gateway Attachments → select `tgw-peer-ohio-mumbai`
→ Actions → **Delete Transit Gateway Attachment** → confirm

Wait for state: **Deleted**

---

## Step 6 — Delete TGW VPC Attachments

### Network Account, Ohio

Console: VPC → Transit Gateway Attachments → delete:
- attach-networking
- attach-shared

Actions → **Delete Transit Gateway Attachment** on each

### Log Account, Mumbai

Console: VPC → Transit Gateway Attachments → delete:
- attach-dev

### Network Account, Mumbai

Console: VPC → Transit Gateway Attachments → confirm attach-dev is deleted

Wait for all attachments to show: **Deleted**

---

## Step 7 — Delete TGW Route Tables

### Ohio (Network Account, us-east-2)

Console: VPC → Transit Gateway Route Tables → select rt-ohio

First remove associations:
→ Associations tab → select all → **Delete association**

Then remove propagations:
→ Propagations tab → select all → **Delete propagation**

Then delete the route table:
→ Actions → **Delete Transit Gateway Route Table**

### Mumbai (Network Account, ap-south-1)

Same steps for rt-mumbai:
- Delete associations
- Delete propagations
- Delete route table

---

## Step 8 — Delete Transit Gateways

### tgw-ohio (Network Account, Ohio us-east-2)

Console: VPC → Transit Gateways → select tgw-ohio → Actions → **Delete Transit Gateway**

> Will fail if any attachments still exist. Ensure Step 6 is complete first.

### tgw-mumbai (Network Account, Mumbai ap-south-1)

Console: VPC → Transit Gateways → select tgw-mumbai → Actions → **Delete Transit Gateway**

Wait for both to show: **Deleted**

---

## Step 9 — Delete RAM Resource Shares

### Ohio share (Network Account, Ohio us-east-2)

Console: RAM → Resource shares → select tgw-share-ohio → **Delete**

### Mumbai share (Network Account, Mumbai ap-south-1)

Console: RAM → Resource shares → select tgw-share-mumbai → **Delete**

---

## Step 10 — Delete VPCs

Delete VPCs in each account. Using "Delete VPC" from console automatically removes:
- Subnets
- Route tables
- Internet gateways

### vpc-networking (Network Account, Ohio)

Console: VPC → Your VPCs → select vpc-networking → Actions → **Delete VPC** → confirm

### vpc-shared (Security Account, Ohio)

Console: VPC → Your VPCs → select vpc-shared → Actions → **Delete VPC** → confirm

### vpc-dev (Log Account, Mumbai)

Console: VPC → Your VPCs → select vpc-dev → Actions → **Delete VPC** → confirm

---

## Step 11 — Delete IAM Roles

### Security Account

Console: IAM → Roles → search ec2-ssm-role → select → **Delete** → confirm

### Log Account

Same: IAM → Roles → delete ec2-ssm-role

---

## Step 12 — Detach and Delete SCPs

**Console:** AWS Organizations → Policies → Service Control Policies

For each SCP:

1. Click the policy → Targets tab → **Detach** from all OUs and accounts
2. Go back → select policy → **Delete policy**

Delete in this order:
- require-cost-center-tag-scp (detach from Workloads OU)
- DenyNonApprovedRegions (detach from Workloads OU)
- DenyDisableCloudTrail (detach from Root)
- DenyLeaveOrg (detach from Root)

---

## Step 13 — Delete Config Rules

**Console:** Config → Rules

For each rule:
→ select rule → Actions → **Delete rule** → confirm

Delete:
- require-cost-center-tag

---

## Step 14 — Remove IAM Identity Center Assignments (Optional)

If fully tearing down SSO access:

**Console:** IAM Identity Center → AWS Accounts → select each account
→ Users and groups tab → Remove all assignments

To delete permission sets:
IAM Identity Center → Permission Sets → select each → **Delete**

---

## Step 15 — Delete Accounts (if created via Account Factory)

> Only do this if you want to fully remove the accounts. This is irreversible.

**Console:** Control Tower → Account Factory → select account → **Close account**

Accounts to close (if no longer needed):
- Networking
- Shared-Services
- Dev
- Stage
- Prod
- Sandbox

> Closed accounts remain visible for 90 days before permanent deletion.

---

## Step 16 — Delete OUs (after all accounts removed)

**Console:** Control Tower → Organization → select OU → **Delete**

Delete in this order (child OUs first):
1. Workloads OU
2. Infrastructure OU
3. Sandbox OU

> OUs cannot be deleted if they still contain accounts.

---

## Quick Reference — Cleanup Order by Region

### Ohio (us-east-2)
- [ ] Terminate ec2-shared
- [ ] Delete ep-ssm, ep-ssmmessages, ep-ec2messages (vpc-shared)
- [ ] Delete sg-shared
- [ ] Remove 10.0.0.0/8 route from vpc-shared and vpc-networking private route tables
- [ ] Delete tgw-peer-ohio-mumbai
- [ ] Delete attach-networking, attach-shared
- [ ] Delete rt-ohio (remove associations and propagations first)
- [ ] Delete tgw-ohio
- [ ] Delete RAM share tgw-share-ohio
- [ ] Delete vpc-shared
- [ ] Delete vpc-networking

### Mumbai (ap-south-1)
- [ ] Terminate ec2-dev
- [ ] Delete ep-ssm, ep-ssmmessages, ep-ec2messages (vpc-dev)
- [ ] Delete sg-dev
- [ ] Remove 10.0.0.0/8 route from vpc-dev private route table
- [ ] Delete attach-dev
- [ ] Delete rt-mumbai (remove associations and propagations first)
- [ ] Delete tgw-mumbai
- [ ] Delete RAM share tgw-share-mumbai
- [ ] Delete vpc-dev

### Global (any region)
- [ ] Delete ec2-ssm-role (Security account)
- [ ] Delete ec2-ssm-role (Log account)
- [ ] Detach and delete SCPs
- [ ] Delete Config rules
- [ ] Remove IAM Identity Center assignments (optional)
- [ ] Close accounts via Account Factory (optional)
- [ ] Delete OUs (optional)
