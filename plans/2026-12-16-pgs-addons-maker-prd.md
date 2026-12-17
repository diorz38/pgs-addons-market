# PRD: PGS Add-ons Maker — Publication Builder & Capability Bridge

- **Date:** 2026-12-16 (Updated 2026-12-17)
- **Status:** Implemented (v1 Capability Bridge & Market CI)
- **Supersedes / Expands:** [2026-12-12-pgs-addons-maker.md](file:///f:/GitHub/designcraft-pubgen/pgs-addons-market/plans/2026-12-12-pgs-addons-maker.md)
- **Repositories:** `designcraft-pubgen` (`crates/pubgen-core`, `crates/pubgen-compile`, `crates/ui-egui`) & `pgs-addons-market`

---

## 1. Problem & Opportunity

Right now, PubGen Studio's headless compiler (`crates/pubgen-compile`) produces high-fidelity BPS publications (`bps_dda`, `bps_brs`), because their specific cover, divider, narrative, table, and TOC rules are implemented cleanly inside `pubgen-compile`.

However, when someone wants a **new publication type** (monograph, annual report, policy brief, institutional statistical bulletin, district profile, custom catalog):
1. **Unbridged author experience:** Hand-editing `addon.json`, `profile.json`, `extensions.json`, `glossary.json`, `.designcraft` templates, and `registry.json` is error-prone and gives no feedback on which features `pubgen-compile` actually honors.
2. **Dead/unwired profile flags:** Several schema fields already defined in `assets/addons/bps_dda/extensions.json`, `corporate_annual/profile.json`, and `academic_monograph/profile.json` (e.g., `horizontal_rules_only`, `paragraph_layout.columns`, dynamic external `.pgsaddon` profile lookup) are not yet fully consumed by `pubgen-compile`. Today, `ProfileManager::get_profile(id)` falls back to `bps_dda` for unknown profile IDs, and `table.rs` renders non-BRS tables with the DDA header/gold styling.
3. **No test-compile loop:** Contributors cannot test-render a synthetic publication from their `.pgsaddon` and inspect page previews before publishing to `pgs-addons-market`.

### Core Product Idea
Build **PGS Add-ons Maker** as a **strict capability bridge** between add-on creators and `pubgen-compile`:
- **Strict v1 Guardrail:** Every option in the Add-on Maker maps 1:1 to a publication element or layout mode that `pubgen-compile` actually implements and renders. Users **cannot** pick unsupported free-form layouts; instead they compose from verified building blocks.
- **Zero Drift (Rust-only, Integrated PGS Studio Mode):** Built as an internal module in **`crates/ui-egui/src/panels/pubgen/addon_maker/`** (`StudioMode::AddonMaker`, accessed via the app bar mode dropdown alongside `DesignCraft`, `Orchestrator`, and `Workbook`), sharing `pubgen-core`, `pubgen-compile`, `theme::Tokens`, and the live DesignCraft cover editor directly inside one binary.

---

## 2. Goals & Non-Goals

### Goals
1. **First-Class `Publication` Market Category:** Introduce `"Publication"` as a top-level category in `pgs-addons-market` (`registry.json` & `index.html`) and PubGen Studio's Add-ons UI (`crates/ui-egui/src/panels/pubgen/addons.rs`), bundling profile, extensions, cover/divider templates, glossary, and starter blueprint as one cohesive publication type (migrating `bps_brs` from split `["Profile", "Covers"]` to `["Publication"]`).
2. **End-to-end Publication Type Authoring (`StudioMode::AddonMaker`):** Allow users to create, configure, edit `.designcraft` covers seamlessly in DesignCraft mode, preview, validate, and export `.pgsaddon` packages inside PGS without writing JSON or ZIP manifests by hand.
3. **Compiler Bridge Parity (`pubgen-compile`):** Wire `pubgen-compile` and `pubgen-core` so every capability exposed in the Add-on Maker produces real, deterministic PDF/EPUB output—no silent fallbacks to `bps_dda`.
4. **Strict Capability Matrix:** Lock UI controls to supported element modes (Cover, Inside Cover, Back Cover, Divider, Narrative, Table, Chart, Map, TOC), with explicit validation diagnostics when required templates or slots are missing.
5. **Live Sample Compile & Preview:** Bundle a synthetic mini-fixture per language (`Id`, `En`, `IdEn`) so authors can click **Test Compile** inside the maker and inspect rendered PNG pages before exporting `.pgsaddon`.
6. **Market-Ready Output:** Export valid `.pgsaddon` archives plus SHA-256, `size_bytes`, preview thumbnails, and a ready-to-paste `registry.json` entry compatible with `pgs-addons-market`.

### Non-Goals (v1)
- Arbitrary visual page-layout scripting, CSS/HTML templates, or Electron/JS/webview plugins.
- Breaking changes to existing `bps_dda` or `bps_brs` output.
- Runtime Rust plugins / dynamic `.dll`/`.so` loading (add-ons remain safe, declarative `.pgsaddon` ZIPs).

---

## 3. Target Users

1. **Internal / Institutional Template Authors (BPS regions, ministries, publishers):** Want to publish official regional editions or new publication series (e.g., *Statistik Daerah*, *Indikator Kesejahteraan Rakyat*, *LAKIP/LPPD*, *Corporate Annual Report*) into `pgs-addons-market`.
2. **Community Contributors:** Supply regional GeoJSON map packs (`peta-*.pgsaddon`), cover templates, glossaries, or custom theme packs.
3. **CI / Maintainers:** Run CLI validation (`pgs-cli addon check`) and `scripts/validate_market.py` on PRs in `pgs-addons-market` to verify integrity, safety limits, SHA-256, and zero secret leakage.

---

## 4. Strict Capability Matrix (Bridge Contract)

Add-ons Maker exposes **only** capabilities backed by `pubgen-compile` and `pubgen-core`. Any new mode added to `pubgen-compile` unlocks the corresponding toggle in the Add-on Maker.

| Publication Element | Declarative Source | Strictly Constrained Options in Maker (v1) | Compiler Target (`pubgen-compile`) |
|---|---|---|---|
| **Document Geometry** | `profile.json` | Page preset (`A4`, `B5`, `Letter`, custom mm), `facing_pages`, margins (`top`, `bottom`, `inside`, `outside` mm) | `executor.rs` (`file.new`) |
| **Page Numbering & Sections** | `profile.json` + `extensions.json` | Front-matter numbering (`none`, `roman_lower`, `arabic`), restart body Arabic at chapter 1 (`bool`), `blank_before_markers` | `executor.rs` (`apply_sections_and_tocs`) |
| **Header & Footer** | `extensions.json` (`header_footer`) | Preset (`none`, `hf-dda`, `hf-brs`, `custom_tokens`), left/right/single templates (`{section}`, `{page}`, `{title}`), font family/size, rules (`header_rule`, `footer_rule`, `top_accent_bar`) | `executor.rs` (`apply_back_cover_and_headers`) |
| **Front Cover** | `templates/covers/*.designcraft` + `profile.json` | Attach/pick `.designcraft` cover template(s) (with `#slot:*` check) OR `PlainText` fallback | `cover.rs` (`draw_cover`) |
| **Inside Cover** | `profile.json` (`include_inside_cover`) | `None`, `GrayscaleFromFrontCover` (BPS style), or `CustomTemplate` (`.designcraft` inside `templates/front_matter/`) | `cover.rs` (`draw_inside_cover`) |
| **Back Cover** | `profile.json` (`include_back_cover`) | `None`, `SolidAutoGenerated`, or `CustomTemplate` (`templates/covers/*_back.designcraft`) | `cover.rs` (`draw_back_cover`) |
| **Chapter Divider** | `templates/dividers/*.designcraft` + `profile.json` | `None` (no divider pages), `PlainHeading`, or `.designcraft` template (`#slot:divider_title`, `#slot:image`), chapter prefix (`BAB`, `Bab`, `Chapter`, `Section`) | `executor.rs` (`divider`, `split_chapter_title`) |
| **Front-Matter Narratives** | `profile.json` + card role settings | Optional structured roles (`publication_note` with placeholder substitution, `preface_with_portrait` `[image1, image2]`, `inline_bilingual_sheet` single-page, or `plain_rtf`) | `executor.rs` (`render_card`, `place_b01_page`) |
| **Chapter Narratives** | `extensions.json` (`paragraph_layout`) | Layout mode: `SingleColumn` (full width), `TwoColumnBilingual` (`Left ID / Right EN` paired), or `TwoColumnMonolingual`; chapter heading block toggle; body/heading fonts & sizes; TM fallback toggle for missing `_en` | `executor.rs` (`place_bilingual_chapter_narrative`, `place_single_chapter_narrative`) |
| **Tables** | `profile.json` (`table_styling`) | Style preset: `BpsGold` (amber rules, `(1)(2)(3)` column number row optional), `BrsMinimal` (single-header BRS), or `HorizontalRulesOnly` (APA 3-line / corporate clean); header alignment; `include_table_footer`; palette | `table.rs` (`emit_table_card`) |
| **Charts & Maps** | `themes.json` + `maps/*.geojson` | Palette colors (`primary`, `accent`, `dark`, palette list), regional GeoJSON maps (`*_desa.geojson` / `_kec.geojson`), chart caption placement | `chart.rs`, `map_catalog` |
| **Table of Contents** | `profile.json` (`nomenclature`) | Supported TOC cards: `ParagraphToc` (`Heading 1`/`Heading 2`, dot leader `". "` vs `"."`, indent, `toc_include_self`, `(Lanjutan)/(Continued)`), `TableList` (`2-col`), `ChartList` (`2-col`) | `executor.rs` (`toc`) |
| **Glossary & Sheet Routing** | `glossary.json` + `profile.json` | ID→EN key-value glossary table + regex patterns for Excel/workbook classification (`cover_patterns`, `divider_patterns`, `narrative_patterns`, `table_patterns`, `chart_patterns`) | `table.rs`, `excel.rs` |
| **Starter Blueprint** | `blueprint.json` *(new optional file)* | Default card stack created when a user picks this publication type (e.g., Cover → TOC → Chapters → Back Cover) | `ProfileService::seed_cards` |

---

## 5. Architecture & Technical Prerequisites

### Phase 0 — Compiler & Container Bridge (Must land cleanly alongside Phase 1)
Before the Add-on Maker UI can promise "what you configure is what compiles":
1. **External Add-on Resolution in `pubgen-core` & `pubgen-compile`:**
   - Allow `ProfileManager` / `CompileConfig` to resolve non-built-in `profile_id`s from installed `addons_dir` or explicit `--addon <PATH>` / embedded `.pubgen` snapshot (`addon_profile.json` / `addon_extensions.json` inside `.pubgen` so projects stay portable across machines!).
   - Stop silently falling back to `bps_dda` when an explicit add-on profile JSON or missing ID is requested (emit a clear diagnostic warning if an add-on is missing).
2. **Honor Declarative Extension Fields in `pubgen-compile`:**
   - `table.rs`: implement `HorizontalRulesOnly` rendering path (no amber fills, crisp top/header/bottom rules) driven by `profile.table_styling.horizontal_rules_only`, plus honor `include_column_number_row`, `alternating_row_fills`, `include_table_footer`, and palette colors.
   - `executor.rs`: consume `AddonProfileExtensions` (`header_footer` tokens/rules, `paragraph_layout.columns`, heading/body font & sizes, `anchor_signature`, `inside_cover` mode, `starter` front-matter roles) instead of hardcoding `hf-dda` / `bps_dda` checks.
   - `cover.rs`: resolve templates relative to the active add-on's `templates_dir` first, then fall back to built-in `assets/addons/bps_dda/templates/`.
3. **Self-Contained Portability (`.pubgen` snapshot):**
   - When a project is saved in `pgs`, embed the resolved `profile.json`, `extensions.json`, and referenced cover/divider `.designcraft` templates inside the `.pubgen` container so `pgs-cli build` works headlessly even without the add-on installed globally.

### Phase 1 — CLI Foundation (`pgs-cli addon`)
Reusable Rust core (`crates/pubgen-core::addon_authoring` + `apps/pubgen-cli`) built on `pubgen-core` + `pubgen-compile`:
- `pgs-cli addon new <id> --kind publication|maps|covers|themes|glossary|ai`
  Scaffolds directory layout, valid `addon.json` (with required `note`), baseline `profile.json`, `extensions.json`, `blueprint.json`, and sample templates.
- `pgs-cli addon check <dir|file.pgsaddon>`
  Runs all `pubgen-core::addons` checks (ID format, reserved ID guard, relative path traversal, size/entry caps, no secrets in `ai_providers.json`, template `.designcraft` slot checks, `blueprint.json` card validation, regex compilation on `sheet_routing`).
- `pgs-cli addon preview <dir|file.pgsaddon> --out <dir>`
  Runs `pubgen-compile` against an embedded minimal synthetic dataset (cover + front-matter + 1–2 chapters + 2-level table + chart + TOC) and exports PDF + page PNG previews.
- `pgs-cli addon pack <dir> [--out addons/]`
  Runs `check`, packs forward-slash `.pgsaddon` ZIP, computes SHA-256 & `size_bytes`, and prints a copy-paste `registry.json` object.

### Phase 2 — Integrated PGS Add-ons Maker Module (`crates/ui-egui` + `StudioMode::AddonMaker`)
Implement the 5-tab Add-ons Maker workspace module directly inside PGS (`crates/ui-egui/src/panels/pubgen/addon_maker/`) and convert the top bar mode switcher into a unified dropdown menu (`DesignCraft`, `Orchestrator`, `Workbook`, `Add-ons Maker`):
- **DesignCraft Template Round-Trip:** "Edit Cover / Divider in DesignCraft" button launches `designcraft` / `pgs` on the `.designcraft` template (or opens an embedded preview canvas), saves back into the add-on project's `templates/` folder, and auto-renders a thumbnail via `designcraft-render`.
- **Wizard / Tabbed Editor (5 Panels):**
  1. **Package Info:** `id`, `name`, `version`, `min_pgs_version`, `author`, `description`, `note`, `provides` badges, live ID/safety validator.
  2. **Page & Structure:** Page size, facing pages, margins, Roman/Arabic numbering, header/footer preset + token editor, inside/back cover mode.
  3. **Templates & Visuals:** Cover(s), Divider(s), Front-Matter slots, Theme color palette editor (`themes.json`), thumbnail generator.
  4. **Content Rules & Glossary:** Strictly constrained dropdowns for Narrative mode, Table style (`BpsGold` / `BrsMinimal` / `HorizontalRulesOnly`), TOC options, Sheet Routing tester (paste sample sheet names → see classification), `glossary.json` grid.
  5. **Starter Blueprint & Preview Export:** Define default starter cards; run **Test Compile** (powered by `pubgen-compile`) showing side-by-side rendered page PNGs + diagnostic list; click **Export `.pgsaddon` + Copy `registry.json`**.

### Phase 3 — Market Category `"Publication"` & `pgs-addons-market` Integration
- **First-Class `"Publication"` Category (Bundles All Elements as One Type):**
  - Update PubGen Studio's Add-ons Market UI (`crates/ui-egui/src/panels/pubgen/addons.rs`): add `"Publication"` first in `dropdown_categories` (`["Publication", "Maps", "Covers", "Templates", "Themes", "Glossary", "AI Presets"]` — retiring the split `"Profiles"` / `"Profile"` vs `"Covers"` confusion for full publication packs) and add a `"Publication"` badge/banner style in `category_visual`.
  - Update `pgs-addons-market/registry.json` & `pgs-addons-market/index.html`: migrate `bps_brs` from `"provides": ["Profile", "Covers"]` to `"provides": ["Publication"]`, and add category filter pills in `index.html` with `Publication` highlighted.
  - Default **Add-ons Maker** and `pgs-cli addon new --kind publication` / `pgs-cli addon pack` to emit `"provides": ["Publication"]` whenever a package bundles a `profile.json` + templates as a complete publication style (while still supporting standalone `Maps`, `Covers`, `Themes`, `Glossary`, or `AI Presets` add-ons).
- **CI Validation:** GitHub Actions PR workflow in `pgs-addons-market` (`.github/workflows/validate-market.yml` + `scripts/validate_market.py`) verifying `registry.json` `sha256` & `size_bytes`, checking `"Publication"` packs include a valid `profile.json` + templates, scanning `ai_providers.json` for secrets, and ensuring `preview_urls` / `thumbnail_url` assets exist.

---

## 6. Success Criteria & Acceptance Tests

1. **Non-BPS Publication Test:** Using only the Add-on Maker (zero Rust code edits), a contributor can build an **`academic_journal` or `corporate_report.pgsaddon`** using `HorizontalRulesOnly` tables, custom A4/B5 margins, custom `.designcraft` cover & divider templates, English-only headers/footers, and custom `Daftar Isi`/TOC labels — and `pgs-cli build` renders a clean, zero-error PDF matching the configured rules.
2. **Constraint Safety:** Invalid IDs (`bps_dda`, uppercase, traversal paths), invalid regexes in `sheet_routing`, missing required cover slots, oversized ZIPs, or accidental API key fields are blocked before `.pgsaddon` export.
3. **Round-Trip Portability:** A `.pubgen` project created with a custom `.pgsaddon` compiles identically in both PubGen Studio (`pgs`) and headless CLI (`pgs-cli`).
4. **Market CI Validation:** `pgs-cli addon check` and `scripts/validate_market.py` pass on every existing `.pgsaddon` currently in `pgs-addons-market/addons/` (`bps_brs.pgsaddon` and all 27 `peta-*.pgsaddon` packs).

---

## 7. Decisions (Resolved for v1)

1. **Packaging & Distribution:** Shipped directly inside the single `pgs` binary (`pubgen-studio`) for both Portable x64 and Microsoft Store, with headless scaffolding/validation/packing exposed via `pgs-cli addon`.
2. **Sample Data Editor:** Test Compile uses the fast built-in synthetic sample dataset by default, with an optional user-supplied `.pubgen` file override (`Pick .pubgen Sample...`) in Tab 5.
3. **Paid/Commercial Market Flag (`access`):** `registry.json` already has `"access": "free"`; keep Add-on Maker neutral on access/licensing while requiring clear `note` attribution.
