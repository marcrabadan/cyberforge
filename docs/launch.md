# CyberForge public beta launch

Lead with the free [rolling patch challenge](https://marcrabadan.github.io/cyberforge/labs.html#patch). Keep the self-hosted release candidate separate from the public browser experience. No claim of production approval, live shell access or certification. Do not select open source or announce paid plans until the owner approves distribution terms and pricing.

## Preview and media

Run the build in [product website](product-website.md), then run `python scripts/launch_media.py` with FFmpeg (libx264, drawtext). The Product website PR workflow attaches cyberforge-launch. Review all frames, logo, GIF and 60-second silent captioned MP4. Use the five numbered images in order. Never use private workspaces. Rebuild after UI changes.

## Product Hunt draft

- Name — CyberForge
- Tagline — Practice cyber incidents without risking production
- Link — https://marcrabadan.github.io/cyberforge/
- Pricing — Free browser labs
- Tags — Cybersecurity, Developer Tools, Education (closest available)
- Description — Can you patch two vulnerable servers while keeping checkout online? CyberForge lets engineers rehearse defensive decisions in 13 browser simulations at four difficulty levels. Investigate logs, diagnose network failures and verify recovery. Review your score, replay the incident or try a harder challenge. Free, with no installation or account required.

### Maker comment

Hi Product Hunt! I'm Marc, a software engineer in Barcelona. I built CyberForge because I wanted a place to practice decisions that are hard to rehearse on a live system.

Try The Critical Security Patch. You have two servers behind a load balancer. Both need an update and checkout has to stay online. What would you check before taking the first one out of rotation?

The labs use simulated systems and a limited command set. You can compare your choices with a worked solution and try again. I'd love feedback on the consequences of your decisions. Which incident do you wish you could have practiced before it happened?

## Other channels

**LinkedIn** — Your maintenance window just opened. Two servers need a patch. Checkout has to stay online. What would you check first? I built CyberForge to practice that decision in a browser. Try the free 10-minute simulation and tell me what felt different from your last deployment. https://marcrabadan.github.io/cyberforge/labs.html#patch

**Dev Hunt** — CyberForge • Infrastructure incident simulations for engineers. Explore dependencies, rehearse a rolling patch and verify service recovery. Try 13 scenarios with scored reviews in your browser.

**Show HN: CyberForge – Practice security patches and infrastructure failures** — I built a browser simulator for defensive operations. The models use fictional data and deterministic state transitions. I'm interested in cases where a correct operational choice would produce a different outcome in your environment. https://marcrabadan.github.io/cyberforge/labs.html

**Community post** — I made a small rolling patch simulator. Which signals would you need before putting a server back in rotation? I've included capacity, application checks and version checks. What would you add? Only post where maker links are welcome. Disclose authorship and tailor the example to each community.

## Rollout

Seven days before publishing, ask five engineers to start a lab unassisted. Aim for a first action within 30 seconds. Collect friction points and test mobile, desktop, exports, opt-out and public links. Check GitHub issues and release notifications are enabled. Verify branding, rights and current Product Hunt rules. Prepare a personal maker profile, submit the draft, attach actual media and review the preview. Schedule only with owner approval. On launch day check the live link, reply to questions and invite feedback without soliciting votes. Post one technical walkthrough the following day. Review feedback after one week and at day 30.

Initial 30-day hypotheses per 1,000 visits — 300 starts, 100 finishes, 40 second challenges, 15 actionable comments and three team conversations. Treat totals as estimates. Do not equate clicks with subscriptions, leads or sales. Interview interested teams about private exercises before testing Pro at €9.99/month or Teams at €24.99/seat/month. No billing in this release.

## Privacy and feedback

The public site has no tracking backend. In the FAQ area choose Optional beta feedback to count actions locally. Review and download the JSON manually, then switch off to erase it. Progress has separate consent in the catalog. For a moderated beta, ask volunteers for the counters only. A report export records an export attempt, a team demo click opens a public issue draft and a watch click opens GitHub. None prove a conversion. Count confirmed requests separately. Browser closing or interrupted navigation can undercount abandonment. These local samples cannot estimate unique visitors or site-wide conversion. To add a hosted collector later, first select a provider and define retention, consent, and privacy disclosure. Keep the log viewer offline.

GitHub issues are public. Use the template for generic requests only. If a private contact is approved, replace the data-demo link with that contact and change its label and privacy copy. No form submits automatically. Never request customer logs, real topology files or personal details in public issues.
