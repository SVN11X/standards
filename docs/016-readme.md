[Lee esta página en español](016-readme.es.md)

# 016. The README

The owner decided on 2026-12-28 that every repository has `README.md` in Spanish and `README.en.md` with the same content in English. Both must work for someone who knows nothing about the topic. The rest of the repository stays in English.

In this repository, every page a README links also has a Spanish version next to it, with a name that ends in `.es.md`. AI tools read the English one.

## Order of the page

Each section asks a little more of the reader than the one before. A reader can stop at any point and keep something useful.

1. A link to the other language, the name, and one sentence that says what the project does without technical words.
2. One picture that shows the result or the idea: a screenshot, a short recording, an illustration or a diagram.
3. The idea in one minute: a real situation of someone who uses this project, the problem they have, and what changes, in up to four steps.
4. The words the reader will find, each defined in one line. Leave out the words the page does not use.
5. Quick start: what to install first, commands to copy, and the real output that appears when it worked ([Make a README](https://www.makeareadme.com/)).
6. One step further: the parts and how they connect, with an image and a sentence that says the same.
7. Go deeper: links to `docs/` for commands, options, layout and internals.
8. How to contribute, and the license.

## Pictures and icons

- Show the real product when there is something to see. Before publishing a screenshot, look for personal data in it.
- Never use Mermaid in a README. The owner rejected it on 2026-12-28. Draw an SVG with icons in `docs/images/`, with one file per language when it has text. Other repositories may keep Mermaid in `docs/`. This one does not.
- In this repository a program draws the images, so all share one style ([the style of the images](018-image-style.md)).
- Show the change: before and after, with the part that matters highlighted.
- Write the labels inside the image, next to what they name, and leave out what does not explain. Both helped learning in the experiments Mayer reviews ([Mayer's principles](https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf)).
- Draw for a phone: a width of 840 and text of 24 or more, so it is still readable at 330 px.
- Give every picture an alt text that says what it shows, and repeat its message in the text. A diagram needs both ([W3C, complex images](https://www.w3.org/WAI/tutorials/images/complex/)).
- An icon goes next to the word it stands for, never in its place, and only where it helps to tell items apart.
- Give an SVG its own background, so it reads in the light and dark themes of GitHub.

## Length and words

- Aim for a page that is read in about three minutes. This is a target of the standard, not a measured limit.
- Move what only some readers need to `docs/` and link it. Two levels are enough: designs with more than two levels usually have low usability ([Nielsen Norman Group](https://www.nngroup.com/articles/progressive-disclosure/)).
- Explain with an example of the reader's own situation, not with a comparison from another subject. The harder the idea, the more an example helps ([Digital.gov](https://digital.gov/guides/plain-language/writing/style)).
- Define a technical word where it first appears. Use one idea per sentence.
- Use relative links for files of the repository, as [GitHub recommends](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes).
- Never invent a result, a number or a screenshot to fill a section.

## The description on GitHub

The panel at the right of the repository has one sentence in Spanish that says what the project does. It comes from `github.description` in `.standard.yml`, and `standard.py github . --apply` publishes it.

## What the check looks at

`standard.py check` warns when `README.en.md` is missing, when a page does not link the other, when a page is not in its language, when it has no picture and when it uses Mermaid. It also warns when `github.description` is in English. The missing file becomes an error in version 2.0.0. `python scripts/text_check.py check README.md README.en.md` measures how hard the text is to read. No program knows whether a person understood it: ask someone from outside the topic to explain the project back.

## Evidence and its limits

- GitHub lists what a README answers: what the project does, why it is useful, how to get started, where to get help and who maintains it.
- A study of 1,950 READMEs found that those of popular projects are mostly organized with lists and images ([Venigalla and Chimalakonda, 2022](https://arxiv.org/abs/2206.10772)). It is a correlation. It does not show that images cause popularity or understanding.
- The order and the length above are decisions of this standard based on those sources. They were not tested with readers yet.
