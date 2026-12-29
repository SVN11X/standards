[Lee esta página en español](018-image-style.es.md)

# 018. The style of the images

Every image drawn for this repository looks like one family, whoever draws it. Nobody chooses a color or a size by hand: a program draws them all from the same style.

![The eight colors with their meaning and the twenty icons with their name.](images/style.en.svg)

## How it works

| File | What it holds |
| --- | --- |
| `docs/images/style.yml` | The style: colors, text sizes, borders and icons |
| `docs/images/diagrams.yml` | The content: the texts of each image in Spanish and English |
| `scripts/diagrams.py` | The program that joins both and draws the images |

Change a color in `style.yml`, build again, and every image changes together.

## The rules

- **A color has one meaning.** Blue is always a rule and green is always something correct. The text and the icon say it too, because some people do not tell colors apart.
- **An idea has one icon.** A new idea gets its icon in `style.yml` first, with its name in both languages.
- **Three text sizes.** 32 for the title, 28 for the name of a card and 24 for its detail. The image is 840 wide, so it can be read on a phone.
- **A title that asks a question.** It says what the image answers.
- **Short texts.** A detail has two lines at most. The program stops when a text does not fit.

## The five formats

| Format | When to use it | Example |
| --- | --- | --- |
| `steps` | One thing happens after another | [How the order is kept](images/overview.en.svg) |
| `compare` | Several things with no order | [When hooks act](images/hooks.en.svg) |
| `folders` | Which folders each place has | [What each profile gets](images/profiles.en.svg) |
| `before-after` | A problem and how it ends | [Where the tests are](images/situation.en.svg) |
| `cycle` | Something that can go back to be fixed | [How a change is checked](images/check-flow.en.svg) |

`palette` draws only the image at the top of this page.

## Make or change an image

1. Write its texts in `diagrams.yml`, with a format, a title and an `alt` text that says what it shows.
2. Run `python scripts/diagrams.py build`. It draws `NAME.es.svg` and `NAME.en.svg`.
3. Look at both images at the size of a phone.
4. Run `python scripts/diagrams.py check`.

Never edit an SVG by hand. The check compares each one with what the program draws, and it runs with the tests on every change.

The pages of `docs/` have no Mermaid either, so no diagram looks different from the rest.
