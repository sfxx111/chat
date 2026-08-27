interface BrandMarkProps {
  size?: "small" | "large";
}


export function BrandMark({ size = "small" }: BrandMarkProps) {
  return (
    <span className={`brand-mark brand-mark-${size}`} aria-label="研效 AI">
      <span aria-hidden="true">AI</span>
    </span>
  );
}
