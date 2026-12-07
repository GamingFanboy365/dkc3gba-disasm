# Wiki

MediaWiki articles about *Donkey Kong Country 3* (Game Boy Advance): one article per in-game subject (worlds, levels,
characters, enemies, items, minigames) and technical articles on the ROM's formats and subsystems. They're written
from this repo's findings (`docs/`, `symbols/`, the extracted data) in our own words.

* `articles/<Title>.wiki`: one page each. The file name is the page title, with spaces as underscores.
* `templates/<Name>.wiki`: the templates the articles use; import them as `Template:<Name with spaces>`. For example,
  `Infobox_level.wiki` becomes `Template:Infobox level`. The infoboxes need the ParserFunctions extension (`#if`).
* `images.json`: every image the articles reference, mapped to the `tools/extract.py` output it comes from.

## Importing into a MediaWiki

```bash
python3 tools/extract.py all
```

```bash
python3 tools/wiki_images.py
```

```bash
php maintenance/importTextFiles.php --prefix "Template:" --overwrite wiki/templates/*.wiki
```

```bash
php maintenance/importTextFiles.php --overwrite wiki/articles/*.wiki
```

```bash
php maintenance/importImages.php wiki_images/
```

`importTextFiles.php` takes the page title from the file name; set `$wgCapitalLinks` as usual. The images are
ROM-derived and are never committed (`wiki_images/` and `extracted/` are git-ignored).

`python3 tools/wiki_check.py --list-missing` reports links to pages that don't exist yet, unknown templates and
images missing from the manifest.
