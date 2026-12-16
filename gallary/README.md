# K-POP WHAT IF / Gallary
Independent Cloudflare Worker with D1 metadata and private R2 images. The production menu link is staged on this branch only. Do not merge it until the custom domain responds.
## Deploy
1. With the existing Cloudflare account credentials, create D1 roleplay-gallary and R2 roleplay-gallary-images. Replace the D1 placeholder in wrangler.toml.
2. From gallary/: npx wrangler d1 execute roleplay-gallary --remote --file=schema.sql
3. Set a unique 32+ character INGEST_TOKEN using npx wrangler secret put INGEST_TOKEN, then npx wrangler deploy. Confirm the custom domain and TLS.
4. Verify GET /api/images, gallery search, individual image routes and downloads, and sitemap before enabling the menu link on main.
5. POST /api/admin/publish: Authorization Bearer INGEST_TOKEN, multipart form with metadata JSON (id, idol, group_name, concept, title, tags, rights_reference, distribution_approved=true), image0..3 and thumb0..3 (WebP). Only publish works approved for commercial derivative distribution including download. Raw reference images must never be uploaded. The API returns 201 on success or 200 for an already published episode.
## Automation
See automation/settings.json for agreed defaults. The current branch does not start scheduled jobs or publish to social platforms. Existing Instagram uploader and runner credentials must be verified in their actual execution environment; keep the new YouTube OAuth identity separate. Never replace existing channel credentials. For each episode, use a verified adult member and approved source, verify public profile facts, generate four independent edits from that original (never the AI profile), export 1080x1920 and thumbnail WebP, render the video, then publish only after rights and quality validation. AI disclosure does not replace permission. Do not publish real-looking political endorsement or misleading factual claims. No paid test is performed by this branch.
