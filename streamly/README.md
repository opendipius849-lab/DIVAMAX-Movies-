# Streamly — open cinema + live TV

A production-style streaming site built with Next.js 14 (App Router). It plays **27 public-domain and openly licensed films** straight from the Internet Archive and browses **10,000+ live TV channels** through the FreeTV public directory, all inside one custom player.

## Run locally

```bash
npm install
npm run dev      # http://localhost:3000
```

Production:

```bash
npm run build && npm start
```

Node 18+ (tested on Node 22).

## Deploy on Render

Streamly is a second web service in the same repository. `render.yaml` already
contains it, so a blueprint sync creates it for you. If you create it by hand
in the Render dashboard:

| Setting | Value |
| --- | --- |
| Root Directory | `streamly` |
| Build Command | `npm install && npm run build` |
| Start Command | `npm start` |
| Plan | Free |
| Health Check Path | `/` |

No database and no environment variables are needed. The site works out its own
public address from `RENDER_EXTERNAL_URL` for metadata, `sitemap.xml` and
`robots.txt`. If you later add a custom domain, set `NEXT_PUBLIC_SITE_URL` to it
(for example `https://streamly.example`) and redeploy so the sitemap and share
links use the new address.

This service is separate from the Flask DIVAMAX site; deploying one does not
change the other.

## What's inside

| Area | Route | Notes |
| --- | --- | --- |
| Home | `/` | Featured hero, trending grid, collection rails, Live TV call-out |
| Movies | `/movies` | URL-synced search, genre chips, sort, empty state, reset |
| Film page | `/movies/[slug]` | Poster, synopsis, credits, licence, player, similar films |
| Collections | `/collections`, `/collections/[slug]` | Public Domain, Film Noir, Late Night, Open Movies, Quick Watch |
| Live TV | `/channels` | Search, category + country filters, online toggle, sort, paging |
| Channel page | `/channels/[id]` | HLS player, feed switcher, copy stream URL, related channels |
| Watchlist | `/watchlist` | Saved in `localStorage` only |
| API | `/api/movies`, `/api/movies/[slug]`, `/api/channels`, `/api/channels/meta`, `/api/channels/[id]`, `/api/channels/[id]/logo` | JSON |

## Film catalogue

Every film in `src/lib/catalog-data.ts` was resolved against the Internet Archive metadata API: real identifier, real file name, real byte size, and the licence URL recorded by the uploader. Stream and poster URLs are built from those two verified values (`https://archive.org/download/{identifier}/{file}` and `https://archive.org/services/img/{identifier}`).

Films include *Charade*, *Metropolis*, *Nosferatu*, *The General*, *Night of the Living Dead*, *His Girl Friday*, *Detour*, *Scarlet Street*, *The Stranger*, *D.O.A.*, *The Hitch-Hiker*, *Beat the Devil*, *Gulliver's Travels*, *Battleship Potemkin*, *Carnival of Souls*, *The Last Man on Earth*, *McLintock!*, *Suddenly*, *Plan 9 from Outer Space*, *The Little Shop of Horrors* and Blender Studio's open movies (*Big Buck Bunny*, *Sintel*, *Tears of Steel*, *Elephants Dream*, *Cosmos Laundromat*, *Spring*, *Agent 327*, *Caminandes 2*).

## Live TV

The upstream directory is a public JSON API:

| Upstream | Used for |
| --- | --- |
| `GET /api/meta` | Directory statistics |
| `GET /api/categories` | Category facets with counts |
| `GET /api/countries` | Country facets with counts |
| `GET /api/channels?q=&category=&country=&online=1&sort=&page=&limit=` | Channel list |
| `GET /api/channels/{id}` | Channel detail + stream list (HLS URLs) |
| `GET /logo/{id}` | Channel logo |

The browser **never** calls that host. `src/lib/freetv.ts` is a server-only client; `/api/channels*` are same-origin Next.js routes that validate input (channel ids match `^[A-Za-z0-9._-]{1,80}$`, page capped at 500, limit restricted to 12/24/48), add the upstream `Origin`/`Referer` headers, and cache responses for 60–600 s. The logo route proxies the image and redirects to an inline SVG placeholder when a channel has no artwork.

Playback uses `hls.js` (a dependency, bundled by Next.js) with native HLS fallback for Safari. Streams are H.264/AAC, so Chrome, Edge, Safari and Firefox all play them. If a browser cannot decode H.264, or a feed is offline or geo-blocked, the player shows the reason plus **Retry** and **Open stream source**.

## Notes and caveats

- Channel streams are third-party public feeds indexed by FreeTV (which aggregates the iptv-org project). Any individual channel can go offline or be geo-blocked at any time; the UI labels this and offers retry/source links.
- Films are hosted by the Internet Archive and remain the property of their rights holders. Licence metadata is recorded by the uploader; check the Archive item page before reusing anything.
- Posters are loaded from `archive.org/services/img/{identifier}`, so no binary artwork is committed to this repository.
- No environment variables are required. `FREETV_API_BASE` can override the upstream directory host.

## Project layout

```
src/
  app/            routes (home, movies, collections, channels, watchlist, api)
  components/     Header, Footer, players, filters, cards, watchlist provider
  lib/            catalog-data.ts (verified catalogue), catalog.ts, freetv.ts, types.ts
```
