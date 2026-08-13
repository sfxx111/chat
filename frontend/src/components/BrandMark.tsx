interface BrandMarkProps {
  size?: "small" | "large";
}


export function BrandMark({ size = "small" }: BrandMarkProps) {
  return (
    <span className={`brand-mark brand-mark-${size}`} aria-label="虾聊">
      <span aria-hidden="true">🦐</span>
    </span>
  );
}
