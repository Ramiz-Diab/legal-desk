# Legal Desk: page design

One right-to-left Hebrew page that looks like a legal document, not like a chat app. The values below are the ones in `legal_desk/static/style.css`.

## Layout

| Area | Content |
|:--|:--|
| Right rail (15rem) | Name, new conversation, client cases, recent conversations |
| Center | Scope tabs and case selector, then the conversation, then the question box |
| Left panel (23rem) | Every retrieved passage, with its status |

- The question box is one line high and grows upward with a long question, up to five lines.
- The question box stays at the bottom edge of the screen. Asking, typing, or changing the scope does not move it.
- Up to 1180px wide, the passages move below the answer. Up to 800px, the rail becomes a top bar.
- No text or control is wider than the screen at 1440, 1024 or 390px.

## Text

| Size | Use |
|:--|:--|
| 14px | Sources, labels, details |
| 16px | Text and controls |
| 20px | The question, contract quotes, meeting time |
| 24px | Page title and name, a quote that is itself the answer |
| 28px (24px on a phone) | The answer |

Two typefaces, each with one job. The app speaks in Noto Sans Hebrew. Words copied from a document are always in Frank Ruhl Libre, a book typeface, so the reader can see what is a quote and what is not.

## Colors

| Color | Use |
|:--|:--|
| `#21406f` ink blue | Actions, links, the selected tab and case |
| `#a3420f` rust | The period in the answer, and the scales in the logo |
| `#1c1d1f` / `#5a5c61` | Text / secondary text |
| `#ffffff` / `#f3f3f4` / `#d3d4d7` | Page / side panels / lines |
| `#1d5c3a` green | A passage in force, or used for the answer |

## Rules

- Buttons, tabs and example questions are at least 44px high; the send button is 40px, and 44px on a phone. Small links and expandable lines are at least 24px.
- Parts are separated by a line and space, not by cards. Corners are square or nearly square (4px at most).
- The status of a passage is a word, without a badge. The period of a replaced clause is struck out, as in a marked-up contract.
- An icon is used only where it is the control itself: new conversation and send.
- No gradients, decorative pictures, chat bubbles or colored side bars.
- Keyboard focus always has a visible blue ring.
- The calendar tile shows the date that the meeting tool returned.
- Nothing is loaded from the network. The fonts are in the project.

## Sources

- **Fonts:** [Noto Sans Hebrew](https://github.com/notofonts/hebrew) and [Frank Ruhl Libre](https://github.com/fontef/frankruhllibre), SIL Open Font License 1.1. The licenses are in `legal_desk/static`.
- **First color and font direction:** [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) (MIT). The colors were changed afterwards.
- **Sizes and layout review:** [Impeccable](https://github.com/pbakaus/impeccable) (Apache 2.0).
- **What makes a page look generic:** [Supercharge Design](https://supercharge.design/blog/60-signs-of-ai-slop-in-ui-design), [The Fountain Institute](https://www.thefountaininstitute.com/blog/signs-vibe-coded-ui) and [SaaSUI](https://www.saasui.design/blog/saas-ui-looks-ai-generated), accessed 30.12.2026.

These are design guides used while building. No code from them is in this project.
