# Translation job instructions

Translate each English value in the input job into its target locale.
Use the mod namespace, key, and adjacent rows to understand where each
string appears. Follow Linggango's source text for pack-specific mechanics.
Use the supplied glossary, established Minecraft terms, and existing names
from the same mod when they fit the context.

- Use short, natural wording. Keep names, buttons, and JEI tooltips close
  to the original length where practical. Aim for similar width per line.
  Use familiar short forms, such as «ПКМ» for right-click in Russian.
- For gameplay instructions, prefer familiar words and direct verbs. Put the
  action or effect first. Use short sentences for separate effects and avoid
  literal English phrasing, formal wording, and unnecessary repetition.
- Preserve the meaning when a translation needs more space. Keep numbers,
  units, conditions, and distinctions between mechanics. Avoid added
  explanations, filler, and awkward abbreviations.
- Keep names and terms consistent across related items and strings.
  Translate names and lore in the mod's tone. If the context is ambiguous,
  choose wording that keeps the original meaning without guessing how a
  mechanic works.

Return a single JSON object with the zero-based row IDs as string keys and
the translated values as strings. For example, `{"0":"Медный молот"}`.
Include every ID exactly once. Copy empty or whitespace-only values as supplied.
Preserve placeholders, Minecraft formatting
codes, line breaks, and tabs in their original order. Keep any identifiers
or markup embedded in the text intact.
