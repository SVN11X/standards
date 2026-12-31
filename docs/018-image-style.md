[Lee esta página en español](018-image-style.es.md)

# 018. The style of the images

Every image drawn for this repository looks like one family, whoever draws it. Nobody chooses a color or a size by hand: a program draws them all from the same style.

![The eight colors with their meaning and the twenty icons with their name.](images/style.en.svg)

## How it works

| File | What it holds |
| --- | --- |
| `docs/images/style.yml` | The style: colors, text sizes, borders and icons |
| `docs/images/diagrams.yml` | The content: the texts of each image in Spanish and English |
| `docs/images/brands.yml` | The official icons of products: where they come from and what they are allowed for |
| `scripts/diagrams.py` | The program that joins everything and draws the images |

Change a color in `style.yml`, build again, and every image changes together.

## The rules

- **A color has one meaning.** Blue is always a rule and green is always something correct. The text and the icon say it too, because some people do not tell colors apart.
- **An idea has one icon.** A new idea gets its icon in `style.yml` first, with its name in both languages.
- **Three text sizes.** 32 for the title, 28 for the name of a card and 24 for its detail. The image is 840 wide, so it can be read on a phone.
- **A title that asks a question.** It says what the image answers.
- **Short texts.** A detail has two lines at most. The program stops when a text does not fit.

## Which icon to use

| If the image is about | Use | Example |
| --- | --- | --- |
| A technology or a language | Its official icon, with its full name | Power BI, Python |
| A topic or a situation | An icon of our own, from `style.yml` | A company, a database |
| An action or a state | An icon of our own, from `style.yml` | Check, approve |

![Twenty-four icons of our own with their name: web site, program, data, circuit, thesis, cloud, database, table, company, team, money, date, search, download, health, food, sport, video, audio, slides, robot, shopping, network and image.](images/situations.en.svg)

## Official icons

![Nineteen official icons with their name: four of SAP, six of Microsoft, three of Google Cloud, Python, JavaScript, TypeScript, HTML5, Git and GitHub.](images/brands.en.svg)

An official icon goes in a white card, with its original colors and shape. This is how those of SAP look with those of Microsoft inside an image, and those of Google Cloud:

![SAP HANA Cloud keeps the sales, Azure Data Factory copies them and Power BI shows them in a report.](images/sales-report.en.svg)

![Cloud Storage receives the files, BigQuery analyzes them and Looker shows them in a report.](images/files-report.en.svg)

| Icons | Owner and origin | What it is allowed for |
| --- | --- | --- |
| SAP HANA Cloud, SAP Datasphere, SAP Analytics Cloud, SAP Integration Suite | [SAP](https://github.com/SAP/btp-solution-diagrams) | Apache 2.0, an open license |
| Azure Data Factory, Azure SQL Database | [Microsoft](https://learn.microsoft.com/en-us/azure/architecture/icons/) | Diagrams, training and documentation |
| Power Apps, Power Automate | [Microsoft](https://learn.microsoft.com/en-us/power-platform/guidance/icons) | Diagrams, training and documentation |
| Microsoft Fabric, Power BI | [Microsoft](https://learn.microsoft.com/en-us/fabric/fundamentals/icons) | Diagrams, training and documentation |
| BigQuery, Cloud Storage, Looker | [Google](https://cloud.google.com/icons) | Diagrams and technical documentation |
| Python | [Python Software Foundation](https://www.python.org/community/logos/) | To refer to the language, with the logo unaltered |
| JavaScript | [Christopher Williams](https://github.com/voodootikigod/logo.js) | MIT, an open license. It is the logo of the community, the language has no official one |
| TypeScript | [Microsoft](https://www.typescriptlang.org/branding/) | To refer to the language, with the logo unaltered |
| HTML5 | [W3C](https://www.w3.org/html/logo/) | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), an open license |
| Git | [Jason Long](https://git-scm.com/community/logos) | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), an open license |
| GitHub | [GitHub](https://brand.github.com/foundations/logo) | To show that a project uses GitHub, with the logo unaltered |

Each brand belongs to its owner. Its icon being here does not mean that the owner supports this project. The logos of the companies SAP and Microsoft need a separate permission ([SAP](https://www.sap.com/about/legal/trademark.html), [Microsoft](https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks)), so the company is named only in text.

### Where to look for an icon

Look first in the icon repositories that already exist:

| Repository | What it has | What it is used for |
| --- | --- | --- |
| [sap-pptx-template](https://github.com/SVN11X/sap-pptx-template) | 128 official icons of SAP | Copy the icon |
| [gcp-pptx-template](https://github.com/SVN11X/gcp-pptx-template) | 45 official icons of Google Cloud | Copy the icon |
| [iconatlas](https://github.com/SVN11X/iconatlas) | A catalog of more than 50,000 icons of many libraries | Find any other |

With those repositories cloned next to this one, two commands search and copy:

```bash
python scripts/icons.py find "cloud storage"
python scripts/icons.py add cloud-storage
```

The second one copies the file unchanged and writes its origin in `docs/images/brands.yml`. Then add it to the table of this page, in both languages.

The brands that iconatlas shows often come from libraries made by other people. They help to recognize the icon, they are not the original. In that case:

1. Download it from the page of its owner and read what it is allowed for. If it is not allowed, write only the name.
2. Save it unchanged in `docs/images/brands/`.
3. Write in `docs/images/brands.yml` its origin, its terms, the date and its `sha256` fingerprint, a code that changes when the file changes.

The program stops when the origin is missing, when the file is not the original or when the card does not show the full name.

## The six formats

| Format | When to use it | Example |
| --- | --- | --- |
| `steps` | One thing happens after another | [How the order is kept](images/overview.en.svg) |
| `compare` | Several things with no order | [When hooks act](images/hooks.en.svg) |
| `folders` | Which folders each place has | [What each profile gets](images/profiles.en.svg) |
| `before-after` | A problem and how it ends | [Where the tests are](images/situation.en.svg) |
| `cycle` | Something that can go back to be fixed | [How a change is checked](images/check-flow.en.svg) |
| `capture` | What a person will see on their screen | [What appears when it checks](images/capture-check.en.svg) |

`palette` and `catalog` draw only the lists of colors and icons of this page.

## Screenshots

A screenshot shows something real, so it is never drawn or retouched. It is only cropped.

1. Take it signed out when the page is public. Look for emails, paths of your computer, passwords and messages before saving it.
2. Save it as a PNG in `docs/images/captures/`.
3. In `diagrams.yml` use the format `capture`, with the name of the file in `file` and the day in `date`.
4. Write in the page what it shows too. Someone who cannot see it must understand the same.

The program adds the frame and the date. When the real screen changes, take it again.

## Make or change an image

1. Write its texts in `diagrams.yml`, with a format, a title and an `alt` text that says what it shows.
2. Run `python scripts/diagrams.py build`. It draws `NAME.es.svg` and `NAME.en.svg`.
3. Look at both images at the size of a phone.
4. Run `python scripts/diagrams.py check`.

## Images of another repository

Another repository keeps only `docs/images/diagrams.yml`, its captures and the images. The colors, the icons and the official icons are the ones of this page, so every project looks like one family. From this folder:

```bash
python scripts/diagrams.py build --folder ../another-repository/docs/images
```

An idea with no icon is added here first, never in the other repository.

Never edit an SVG by hand. The check compares each one with what the program draws, and it runs with the tests on every change.

The pages of `docs/` have no Mermaid either, so no diagram looks different from the rest.
