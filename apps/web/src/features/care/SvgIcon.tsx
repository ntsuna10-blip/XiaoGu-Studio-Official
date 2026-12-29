// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
import sprite from "./xiaogu-icons.svg?raw";

/** One hidden copy of the XiaoGu symbols; every icon refers to it by ID. */
export const IconSprite = () => <span hidden dangerouslySetInnerHTML={{ __html: sprite }} />;

export function SvgIcon({ id, size = 14 }: { id: string; size?: number }) {
  return (
    <svg width={size} height={size} aria-hidden="true">
      <use href={`#${id}`} />
    </svg>
  );
}
