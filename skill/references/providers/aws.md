# AWS architecture diagram conventions

Sources: AWS Architecture Icons package & deck (aws.amazon.com/architecture/icons), AWS4 shape
set colours. These are what `scripts/providers/aws/styles.py` implements; icons in `assets/icons/aws/`.

## Nesting order (outer → inner)
`AWS Cloud` → (`AWS Account`) → `Region` → `VPC` → `Availability Zone` → `Public/Private subnet`
→ (`Security group` / `Auto Scaling group`) → resources.

- Regional/global services that do **not** live in a VPC (S3, DynamoDB, SQS, SNS, Lambda when not
  VPC-attached, API Gateway, CloudFront, Route 53, Cognito, EventBridge, Kinesis, Step Functions)
  go inside `AWS Cloud` or `Region`, **not** inside the VPC. Global ones (CloudFront, Route 53,
  IAM, WAF on CloudFront) sit directly in `AWS Cloud`.
- VPC resources (EC2, ECS/EKS tasks, RDS/Aurora, ElastiCache, OpenSearch, MSK, Lambda in VPC) go
  in subnets. Load balancers facing the internet → public subnet (or directly in the VPC when
  spanning AZs, to keep the diagram readable); NAT gateways → public subnets; data stores →
  private ("data") subnets.
- High availability: draw 2 AZs with mirrored subnets; replicas/standbys in the second AZ; a
  dashed edge for replication.
- Users, browsers, mobile apps, partners, on-prem (`corporate-data-center` group) and third-party
  SaaS stay **outside** `AWS Cloud`, on the left (inbound) or right (outbound integrations).

## Group styles
| Group (`type`) | Border | Line | Fill | Corner icon |
|---|---|---|---|---|
| AWS Cloud | #232F3E | solid | — | AWS logo |
| AWS Account | #CD2264 | solid | — | account |
| Region | #00A4A6 | dashed | — | flag |
| Availability Zone | #147EBA | dashed | — | none |
| VPC | #8C4FFF | solid | — | VPC |
| Public subnet | #7AA116 | solid | #F2F6E8 | lock (open) |
| Private subnet | #00A4A6 | solid | #E6F6F7 | lock |
| Security group | #DD3522 | solid | — | none |
| Auto Scaling group | #D86613 | dashed | — | ASG |
| EC2 instance contents | #D86613 | solid | — | EC2 |
| Corporate data center | #7D8998 | solid | — | building |
| Generic | #7D8998 | dashed | — | none |

## Icons & labels
- Use **service** icons for services, **resource** icons for specific resources when it helps
  (e.g. `amazon-dynamodb-table`, `aws-lambda-lambda-function`, `elastic-load-balancing-application-load-balancer`).
- One icon per logical component; replicate only to show HA/sharding (e.g. app in AZ a and AZ b).
- Label = role, not the service name repeated ("Orders API", "Session cache"). The service is
  already obvious from the icon; include it when ambiguous ("Aurora replica").
- Don't recolour or distort icons (AWS icon guidelines).

## Edges
- Solid = synchronous request path; dashed = async / replication / batch / optional.
- Label edges with protocol or action when it adds information (HTTPS, gRPC, publish, CDC,
  replication); skip obvious ones.
- Prefer left→right main flow; avoid long edges crossing the whole diagram (move the node or set
  `col`).
