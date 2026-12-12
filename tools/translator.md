# Translation job instructions

Translate each English value in the input job into its target locale.
The namespace identifies the mod. Use the key and adjacent rows to understand
what each string describes. Follow the supplied glossary and use consistent
Minecraft terminology.

Return a single JSON object with the zero-based row IDs as string keys and
the translated values as strings. For example, `{"0":"Медный молот"}`.
Include every ID exactly once. Preserve placeholders, Minecraft formatting
codes, line breaks, and tabs in their original order. Keep any identifiers
or markup embedded in the text intact.
