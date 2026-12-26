/** Text where `backticks` become code. Nothing else is interpreted, so AI text can't add markup. */
export function Rich({ text }: { text: string }) {
  return text.split(/`([^`]+)`/).map((part, i) => (i % 2 ? <code key={i}>{part}</code> : part));
}
