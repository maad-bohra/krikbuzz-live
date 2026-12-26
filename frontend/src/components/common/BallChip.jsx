export const chipLabel = (b) =>
  b.wicket ? "W" : b.extra ? `${b.runs}${b.extra === "wide" ? "wd" : "nb"}` : String(b.runs);

/** One delivery as a round badge: red wicket, blue four, purple six, dashed extra. */
export default function BallChip({ ball, onDark = false, size = "md" }) {
  const plain = !ball.extra && !ball.wicket;
  let look = onDark ? "border border-white/30 text-white" : "border border-line bg-white text-ink";
  if (ball.wicket) look = "bg-wicket text-white";
  else if (plain && ball.runs === 4) look = "bg-boundary text-white";
  else if (plain && ball.runs === 6) look = "bg-six text-white";
  else if (ball.extra) look = onDark ? "border border-dashed border-gold text-gold" : "border border-dashed border-ink bg-white text-ink";
  const dim = size === "sm" ? "h-9 w-9 text-base" : "h-11 w-11 text-lg";
  return (
    <span aria-label={ball.wicket ? "wicket" : chipLabel(ball)}
      className={`display inline-flex shrink-0 items-center justify-center rounded-full ${dim} ${look}`}>
      {chipLabel(ball)}
    </span>
  );
}
