# Web UI third-party components

The production frontend uses dependencies through npm, pinned with package-lock.json. No third-party UI template source, logo or sample mail content is included.

- [Vuetify 3.7.11](https://github.com/vuetifyjs/vuetify/tree/v3.7.11) — MIT ([license](https://github.com/vuetifyjs/vuetify/blob/v3.7.11/packages/vuetify/LICENSE.md)); actual runtime component and theme implementation.
- [Material Design Icons / @mdi/js 7.4.47](https://github.com/Templarian/MaterialDesign-JS) — Apache-2.0, SVG icon paths for the UI library's internal controls; license and notices are distributed by the npm package.
- [Lucide Vue](https://lucide.dev/) — ISC, existing product icon family, unchanged by this migration.
- [Vue](https://github.com/vuejs/core), [Vite](https://github.com/vitejs/vite) — MIT, existing runtime and build tools.

Referenced visual guidelines are [StyleKit Corporate Clean v1.0.0](https://www.stylekit.top/en/styles/corporate-clean), [Email Inbox](https://www.stylekit.top/zh/templates/email-inbox), and [Fixed Sidebar layout](https://www.stylekit.top/en/styles/sidebar-fixed). Their principles informed an independently implemented UI; no template assets or source have been copied.

For distributions of bundled web assets, retain the associated dependency licenses and notices. The source checkout and local build use the original npm packages.
