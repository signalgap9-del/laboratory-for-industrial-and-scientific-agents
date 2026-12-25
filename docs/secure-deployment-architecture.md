# Secure Deployment Architectures for Industrial AI

Status: reference, v1. Date: 2026-12-24.
Purpose: how AI systems are actually deployed into manufacturing networks, and why the constraint structure defines the market. Written for both engineering use and customer-facing conversations.

## 1. The three customer environment classes

| Class | Definition | Consequence |
|---|---|---|
| True air gap | Physically isolated networks — no external connectivity at all | External APIs impossible by construction. Only self-hosted models inside the fence. Defense and some fab environments. |
| Restricted API | Outbound traffic permitted only to allowlisted endpoints | API consumption possible under strict egress control. |
| Open | General internet access | Essentially nonexistent in production manufacturing. |

The first mistake in industrial AI sales is treating air gap as an obstacle. It is a market definition: customers whose data cannot leave are unreachable by API-based competitors, and reachable only by self-hostable software.

## 2. Implementing "API only" restriction

### Network layer

- **Egress allowlisting**: outbound 443 permitted only to specified API domains; everything else denied. DNS is controlled in parallel — private resolvers that refuse non-allowlisted resolution, blocking domain-fronting workarounds.
- **Private endpoints are the correct form**: AWS PrivateLink / Azure Private Link / GCP Private Service Connect route traffic over backbone networks without touching the public internet. Offered at enterprise tiers by major API providers. Architecture: no public IPs on subnets, no NAT path at all where avoidable.
- The mechanism is firewall rules plus routing design — there is no magic. The auditability of the rule set is what customers actually evaluate.

### Data and contract layer

- Enterprise agreements: no-training-on-customer-data clauses, zero-retention endpoints, regional data residency (EU), customer-managed encryption keys.
- Contracts are part of the architecture — a technically perfect pipeline with a training-on-data clause fails the audit.

### Architecture layer — the manufacturing reality

- Manufacturing networks are segmented per the **Purdue model / IEC 62443**: Level 0 (sensors/actuators) through Level 5 (enterprise), with an **industrial DMZ (IDMZ)** between operations and enterprise zones. Equipment networks sit low and isolated; nothing external talks to them directly.
- **Broker pattern**: internal agents never call external APIs directly. A single controlled broker service is the only egress path. The broker inspects, minimizes, and transforms outbound data — recipe parameters, the customer's crown jewels, are tokenized, aggregated, or masked so that only the minimum necessary for inference leaves the fence. Hacking mitigation in practice is not perimeter hardening, it is reducing what exists outside the perimeter at all.

## 3. The threat model, in the order customers actually fear

1. **IP exfiltration** — process recipes and operating conditions are existential assets. This dominates every other concern.
2. **Ransomware** — downtime cost in high-volume manufacturing is measured in millions per hour.
3. **Nation-state intrusion** — real but third in priority for most operators.

Legacy reality: fab networks are often old and flat. The defensive posture is therefore not "we trust our vendors" but "nothing leaves." Customers do not buy because your security is good; they buy because the design makes data departure impossible.

## 4. Market consequences

- Air-gapped and restricted customers cannot purchase per-token API products at all. The only sellable form: **domain-specialized small models running on customer GPUs inside the fence, licensed self-host**.
- Evidence and provenance travel with the artifact: in regulated and audited environments, verification evidence is not a nice-to-have — it is what procurement checks.
- This is the structural reason small specialized models have a durable market even against free frontier APIs: the customers who need them most are unreachable by those APIs.

## 5. LISA implications

- Serving backends must remain vendor-neutral and self-hostable (vLLM/OpenAI-compatible port — already the design).
- Evidence bundles must be inspectable without any network access — already an invariant; this document records *why* it is load-bearing commercially.
- Any future cloud component is a convenience tier only; the product must remain fully functional inside a true air gap.
