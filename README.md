[![CKAN](https://img.shields.io/badge/ckan-2.10-orange.svg?style=flat-square)](https://github.com/ckan/ckan/tree/2.10) [![CKAN](https://img.shields.io/badge/ckan-2.9-orange.svg?style=flat-square)](https://github.com/ckan/ckan/tree/2.9)

# Semantic Tags

`ckanext-semantictags` is a CKAN extension that adds support for ontology-backed keywords for your datasets.
The extension supports two terminology sources (individually or combined):

- Ontologies loaded from the [TIB-hosted Terminology Service](https://terminology.tib.eu/ts/).
- Live [UMLS (Unified Medical Language System)](https://www.nlm.nih.gov/research/umls/) concept lookup via the UMLS Terminology Services (UTS) API, with local PostgreSQL caching for saved tags.

> [!NOTE]
> `ckanext-semantictags` uses the [NFDI4Energy Annotator API](https://service.tib.eu/sandbox/nfdi4energyannotator/docs#/) for tag suggestions from the description which only supports energy-related ontologies at the moment.

## Installation

As usual for CKAN extensions, you can install `ckanext-semantictags` as follows:

```bash
git clone git@github.com:SDM-TIB/ckanext-semantictags.git
pip install -e ./ckanext-semantictags
pip install -r ./ckanext-semantictags/requirements.txt
```

After installing the extension:

1. Add `semantictags` to `ckan.plugins` in your `ckan.ini`. Place `semantictags` **before** `scheming_datasets` and any custom schema or theme plugins so its tag templates and autocomplete snippets take precedence.
2. Ensure CKAN's Redis instance is reachable when UMLS autocompletion is enabled (used as a short-lived bridge between autocomplete selection and dataset save).

## Configuration Options

- `ckanext.semantictags.ontologies` — the TIB Terminology Service ontologies to load into the local vocabulary for semantic tag suggestions
  - Default: (none — can be left empty to use UMLS only, or populated to combine TIB ontologies with UMLS)
- `ckanext.semantictags.allow_free_tags` — whether to allow free-text tags in addition to ontology-based tags
  - Default: `false`
- `ckanext.semantictags.force_reload` — whether to force a reload of the ontologies on startup, instead of using the cached version
  - Default: `false`
- `ckanext.semantictags.tag_suggest` — whether to use the [NFDI4Energy Annotator API](https://service.tib.eu/sandbox/nfdi4energyannotator/docs#/) for tag suggestions from the description
  - Default: `false`
  - Note: Currently, only energy-related ontologies are supported
- `CKAN__UMLS__ENABLED` (environment variable) / `ckan.umls.enabled` / `umls.enabled` (in `ckan.ini`) — enable or disable UMLS autocompletion, save-time caching, and term lookup
  - Default: `false`
- `CKAN__UMLS__API_KEY` (environment variable) / `ckan.umls.api_key` / `umls.api_key` (in `ckan.ini`) — UMLS Terminology Services (UTS) API key used for live UMLS concept search and lazy definition retrieval
  - Default: (none — required for live UTS API queries when UMLS is enabled)

## Usage

In order to initialize the extension, add the following to your start-up scripts, assuming `$CKAN_INI` is the path of your CKAN configuration file:

```bash
ckan config-tool -s app:main $CKAN_INI "ckanext.semantictags.ontologies = YOUR_ONTOLOGY_SHORT_NAME"
ckan -c $CKAN_INI semantictags init --free-tags
```

Replace `YOUR_ONTOLOGY_SHORT_NAME` with the short name(s) of the ontology/ontologies you want to use, e.g. `oeo` for energy systems research related terms. Omit `ckanext.semantictags.ontologies` if you only want UMLS tags.

To enable UMLS in a Docker deployment, set both environment variables in your `.env` file and pass them to the CKAN container:

```dotenv
CKAN__UMLS__ENABLED=true
CKAN__UMLS__API_KEY=your-uts-api-key
```

### Integration with `ckanext-scheming`

To override `ckanext-scheming`'s built-in `tag_string_autocomplete` preset without modifying your dataset schema, prepend `ckanext.semantictags:presets.json` to `scheming.presets` in `ckan.ini`:

```ini
scheming.presets = ckanext.semantictags:presets.json ckanext.scheming:presets.json
```

If your dataset schema does not use the `tag_string_autocomplete` preset, set the snippet directly on the `tag_string` field (resolved under `templates/scheming/form_snippets/`):

If you are using `ckanext-scheming`, change your `tag_string` field declaration to:
```yaml
- field_name: tag_string
  label: Tags
  form_snippet: form_snippets/semantictags_autocomplete.html
```

## UMLS Autocomplete and Caching

When `CKAN__UMLS__ENABLED=true` and a UTS API key is configured, the extension avoids bulk-ingesting UMLS by caching only concepts attached to datasets:

- **Autocomplete (`semantictags_autocomplete`):** Searches the local `semantictags_umls_cache` PostgreSQL table first, then queries the UMLS UTS `/search/current` API for queries of 3 or more characters. Suggestions display `Preferred Name (CUI)` in the dropdown while inserting a sanitized, CKAN-valid tag name into the form field.
- **Persistence on save:** Pending UMLS selections are temporarily cached in Redis (`semantictags:umls:pending:<name>`, 1-hour TTL) during autocomplete and promoted into the `semantictags_umls_cache` PostgreSQL table (`cui`, `ckan_tag_name`, `preferred_name`, `iri`, `definition`) when a dataset is created or updated. Cached UMLS entries persist across TIB ontology reloads.
- **Metadata & lazy definitions:** `package_show` enriches dataset tags with `iri` (`http://linkedlifedata.com/resource/umls/id/<CUI>`), `ontology` (`umls`), `umls_cui`, and `display_name`. Hovering over a tag on a dataset page calls `semantictags_term_details`, which fetches the concept definition from UMLS once on first inspection and stores it in `semantictags_umls_cache` for subsequent requests.

## Commands

`ckanext-semantictags` offers the following commands, assuming `$CKAN_INI` is the path of your CKAN configuration file:

1. `init`: initializes the `ckanext-semantictags` runtime data: sets up the database tables (`tag` metadata and `semantictags_umls_cache`), ensures default configuration options are set, and generates the tag vocabulary.
   ```bash
   ckan -c $CKAN_INI semantictags init
   ```
   Optionally, default values for `allow_free_tags`, `force_reload`, and `tag_suggest` can be set to `true` via flags. These are only applied if no value was previously set in the CKAN configuration — existing configuration values take precedence.
   ```bash
   ckan -c $CKAN_INI semantictags init --free-tags --force-reload --tag-suggest
   ```

## Changelog

If you are interested in what has changed, check out the [changelog](CHANGELOG.md).

## License

`ckanext-semantictags` is licensed under GPL-3.0, see the [license file](LICENSE).
