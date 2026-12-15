# Aproch Health (front-end)

Static front-end rebuild of the captured Aproch Health website pages.

## What's included
- Home page (`/`)
- How It Works (`/how-it-works/`)
- Our Psychologists (`/our-psychologist/`)
- Contact (`/contact/`)
- Crisis Help (`/crisis-help/`)
- Supporting pages present in the site navigation/footer (booking, therapy, nutrition, policy pages, psychologist profiles)

## Build
From `app/`:

```bash
npm install
npm run build
```

This generates static files in `app/dist/` (with `index.html` at the top and each page at its own folder path).

## Run locally (static)
Serve the `dist` folder with any static web server, for example:

```bash
npx serve dist
```

Opening `index.html` directly from disk may not work correctly for fonts/assets/links.

## Notes
- This is a front-end rebuild based on the captured evidence in `capture/`. It does not include the original site's private backend.
- The contact form is a front-end demo (it does not submit to a real server).
- A recorded network capture exists at `capture/original.har`; in Craft Anything, a stand-in backend can be generated from it for front-end testing.
