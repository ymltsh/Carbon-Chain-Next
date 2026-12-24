# Web UI third-party components

The production frontend uses dependencies through npm, pinned with package-lock.json. No third-party UI template source, logo or sample mail content is included.

- [Vuetify 3.7.11](https://github.com/vuetifyjs/vuetify/tree/v3.7.11) — MIT ([license](https://github.com/vuetifyjs/vuetify/blob/v3.7.11/packages/vuetify/LICENSE.md)); actual runtime component and theme implementation.
- [Material Design Icons / @mdi/js 7.4.47](https://github.com/Templarian/MaterialDesign-JS) — Apache-2.0, SVG icon paths for the UI library's internal controls; license and notices are distributed by the npm package.
- [Lucide Vue](https://lucide.dev/) — ISC, existing product icon family, unchanged by this migration.
- [Vue](https://github.com/vuejs/core), [Vite](https://github.com/vitejs/vite) — MIT, existing runtime and build tools.

- [Outfit](https://github.com/Outfitio/Outfit-Fonts) and [Noto Sans](https://github.com/notofonts/latin-greek-cyrillic) — SIL Open Font License 1.1, independently packaged through @fontsource-variable/outfit@5.3.1 and @fontsource-variable/noto-sans@5.3.1. Fonts are bundled and served from the local web application; no CDN. Original copyright and OFL text are included in [public/licenses](public/licenses/) and copied into the production static assets by Vite.

Visual reference: [AstrBot v4.29.4 WebUI](https://github.com/AstrBotDevs/AstrBot/tree/v4.29.4/dashboard), with specific design/structure evidence in [ASTRBOT_UI](../docs/ASTRBOT_UI.md). This project independently implements its own UI around its original letter-delivery API and does not copy AstrBot source code, logos, assets, or example/customer data. AstrBot is a design reference only, not a dependency.

For distributions of bundled web assets, retain the associated dependency licenses and notices. The source checkout and local build use the original npm packages.
