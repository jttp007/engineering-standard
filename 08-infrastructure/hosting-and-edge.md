---
id: infrastructure.hosting-and-edge
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Hosting and edge

## Objective

Put a website or application on the internet with a hosting option sized to the project, behind HTTPS and an edge that absorbs attacks, with the origin reachable only through that edge and spending that cannot grow unnoticed.

## Scope

A short decision guide for small and medium projects on Cloudflare, AWS, and Google Cloud: static sites, containers, and serverless functions, plus the CDN, WAF, DDoS, and cost controls around them. It is a starting point for when a project launches, not a commitment to a provider. Account structure and identity are in the [cloud platforms guide](../14-technology-standards/infrastructure/cloud-platforms.md); domains and DNS in [domains and DNS](../09-networking/domains-and-dns.md); TLS in [TLS and certificates](../09-networking/tls-and-certificates.md).

## Current context (checked 2026-12-07)

- **AWS.** CloudFront has offered flat-rate plans since November 2025 (Free, Pro at $15, Business at $200, and Premium at $1,000 a month) that bundle the CDN, AWS WAF, DDoS protection, Route 53 DNS, and S3 credits with no overage charges, alongside pay-as-you-go pricing. CloudFront's newest viewer security policies are `TLSv1.2_2025` and `TLSv1.3_2025` (TLS 1.3 only), and it supports the hybrid post-quantum key exchanges `X25519MLKEM768` and `SecP256r1MLKEM768` with TLS 1.3. App Runner no longer accepts new customers; AWS recommends Amazon ECS Express Mode (Fargate behind a load balancer from one API call) instead.
- **Google Cloud.** Cloud Run sets a maximum of 100 instances per revision by default, and Google describes the maximum as a cost-safety limit. Ingress can be `all`, `internal`, or `internal-and-cloud-load-balancing`; the last blocks direct internet requests to the `run.app` URL so traffic must pass the external load balancer (with Cloud Armor and Cloud CDN). Budgets only send notifications: Google states that even automated billing shutdown does not guarantee you stay within budget, and that disabling billing can delete resources.
- **Cloudflare.** The recommended origin encryption mode is Full (strict), which validates the origin's certificate; Flexible leaves the origin connection unencrypted. Automatic SSL/TLS picks the strongest mode the origin supports and never downgrades. Cloudflare Registrar sells domains at registry cost, but a domain registered there must use Cloudflare's name servers. Workers with static assets now cover what Pages does, with more features.

## Choosing where to host

| Project | Cloudflare | AWS | Google Cloud |
| --- | --- | --- | --- |
| Static site or single-page app | Workers static assets or Pages | S3 private bucket behind CloudFront with origin access control (tested below) | Firebase Hosting, or a Cloud Storage bucket behind a load balancer with Cloud CDN |
| Container (API, server-rendered app) | Your origin behind the Cloudflare proxy, ideally through Cloudflare Tunnel | ECS Express Mode or ECS on Fargate behind an Application Load Balancer | Cloud Run behind an external Application Load Balancer |
| Small functions or webhooks | Workers | Lambda (function URL or API Gateway) | Cloud Run functions |

Prefer the column where the rest of the project already lives: one provider for hosting, DNS, logs, and billing is easier to secure and to pay for. Cloudflare in front of AWS or Google Cloud is a common, valid split; then follow the origin-protection rules below on both sides.

## Requirements

1. **HTTPS everywhere.** Redirect HTTP to HTTPS, use a minimum of TLS 1.2 at the edge (`TLSv1.2_2025` on CloudFront), send HSTS, and encrypt and verify the edge-to-origin connection (Full (strict) on Cloudflare, HTTPS origins on AWS and Google Cloud).
2. **The origin is reachable only through the edge.** S3 buckets stay private and are read through origin access control; Cloud Run uses `internal-and-cloud-load-balancing`; servers behind Cloudflare accept traffic only through Cloudflare Tunnel or authenticated origin pulls. A direct origin URL bypasses the WAF and the cache.
3. **Edge protection.** A WAF with the provider's managed rules and a per-client rate limit, on top of the provider's always-on DDoS protection.
4. **Security headers at the edge.** HSTS, `X-Content-Type-Options: nosniff`, a frame policy, a referrer policy, and a Content-Security-Policy without `unsafe-inline` or `unsafe-eval` (see [frontend security](../03-frontend/frontend-security.md)).
5. **Caching that cannot leak.** Cache public, static content; never cache responses that depend on cookies, authorization, or the user, and mark them `Cache-Control: private, no-store`.
6. **Spending limits.** A monthly budget with alerts on actual and forecast spend, caps on autoscaling (maximum instances or tasks), and rate limits that stop a flood of requests from becoming a bill. A flat-rate plan is the only hard cap; budgets alone are not.
7. **Everything as code.** Hosting, edge, DNS, and budget defined in infrastructure as code and deployed from a pipeline, as in the tested example below.

## Implementation examples

The module in [`examples/infrastructure/terraform-site`](../examples/infrastructure/terraform-site/main.tf) hosts a static site on AWS. The bucket policy lets CloudFront read objects only for this distribution:

```hcl
Statement = [{
  Sid       = "ReadOnlyThroughThisDistribution"
  Effect    = "Allow"
  Principal = { Service = "cloudfront.amazonaws.com" }
  Action    = "s3:GetObject"
  Resource  = "${aws_s3_bucket.site.arn}/*"
  Condition = { StringEquals = { "AWS:SourceArn" = aws_cloudfront_distribution.site.arn } }
}]
```

Nine `terraform test` runs against a mocked AWS provider check the private bucket and its policy, origin access control signing every request, the HTTPS redirect, the `TLSv1.2_2025` policy and DNS-validated certificate in `us-east-1`, the security headers, the WAF's managed rules and rate limit, the A and AAAA aliases, the budget alerts, and that `unsafe-inline` in the CSP and a zero budget are rejected. Ten configuration mutations each failed a run. Writing the tests found that the certificate-validation pattern common in documentation (`for_each` over `domain_validation_options`) cannot be planned when the certificate's values are unknown, as they are with a mocked provider; the module keys the validation records by the configured domain name instead.

## Anti-patterns

- Cloudflare in Flexible mode, so the origin connection is plain HTTP while the browser shows a padlock.
- A public S3 bucket or a `run.app` URL left open next to the CDN, which lets attackers bypass the WAF.
- Caching pages that contain user data because a cache rule matched too broadly.
- Unlimited autoscaling with no budget alert: a traffic spike or a bot becomes the month's largest bill.
- Hosting chosen per project at random, so every launch uses a different provider, account, and set of controls.

## Security considerations

The edge sees all traffic and terminates TLS, so its account is as sensitive as the domain registrar: use SSO or phishing-resistant MFA and least-privilege API tokens. A WAF reduces common attacks but does not replace secure code or authorization. Record the edge, origin, and any provider in between in the [threat model](../06-security/threat-modeling.md).

## Performance considerations

A CDN serves cached content close to users and absorbs load; long cache lifetimes for fingerprinted assets (`immutable`) and short ones for HTML give fast pages and quick deploys. Scale-to-zero platforms (Cloud Run, Lambda, Workers) add cold-start latency; set a minimum instance count only where it is worth the cost.

## Testing requirements

Test infrastructure code before applying it (as the module's `terraform test` runs do), then check the deployed site from outside: HTTPS redirect, certificate and TLS versions, security headers, that the origin refuses direct requests, and that private pages are not cached.

## AI agent instructions

Do not create, change, or delete hosting, edge, DNS, or billing resources in a real account without the owner's explicit approval; they cost money and are public. Recommend the hosting option that matches where the project already runs. Never suggest Flexible mode, public buckets, or disabling the WAF to fix an error; find the cause.

## Verification checklist

- [ ] Hosting option chosen from the table and recorded with its owner and account.
- [ ] HTTPS redirect, TLS 1.2 minimum, HSTS, and verified edge-to-origin TLS.
- [ ] Origin reachable only through the edge.
- [ ] WAF with managed rules and a rate limit.
- [ ] Security headers including a CSP without `unsafe-inline`.
- [ ] Private responses never cached.
- [ ] Budget alerts and autoscaling caps in place.

## References

- AWS: [CloudFront flat-rate pricing plans](https://aws.amazon.com/about-aws/whats-new/2025/11/aws-flat-rate-pricing-plans), [viewer protocols and ciphers](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html), [App Runner availability change](https://docs.aws.amazon.com/apprunner/latest/dg/apprunner-availability-change.html)
- Google Cloud: [Cloud Run maximum instances](https://docs.cloud.google.com/run/docs/configuring/max-instances), [Cloud Run ingress](https://docs.cloud.google.com/run/docs/securing/ingress), [disabling billing with notifications](https://docs.cloud.google.com/billing/docs/how-to/disable-billing-with-notifications)
- Cloudflare: [SSL/TLS encryption modes](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/), [Registrar](https://developers.cloudflare.com/registrar/), [migrating from Pages to Workers](https://developers.cloudflare.com/workers/static-assets/migrate-from-pages/)

## Last reviewed

2026-12-07. Sources checked on that date. Review again before launching a project on one of these providers.
