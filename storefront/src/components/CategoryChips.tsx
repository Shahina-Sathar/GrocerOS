import type { Category } from "../types";
import { categoryStyle } from "../utils/categoryStyle";

interface CategoryChipsProps {
  categories: Category[];
  active: number | null;
  onSelect: (id: number | null) => void;
}

export function CategoryChips({ categories, active, onSelect }: CategoryChipsProps) {
  return (
    <div
      role="toolbar"
      aria-label="Filter by category"
      className="no-scrollbar -mx-4 flex snap-x gap-2 overflow-x-auto px-4 py-1 sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8"
    >
      <button
        type="button"
        aria-pressed={active === null}
        onClick={() => onSelect(null)}
        className={active === null ? "chip-active" : "chip-idle"}
      >
        All
      </button>
      {categories.map((cat) => {
        const { icon: Icon } = categoryStyle(cat.name);
        const isActive = active === cat.id;
        return (
          <button
            key={cat.id}
            type="button"
            aria-pressed={isActive}
            onClick={() => onSelect(isActive ? null : cat.id)}
            className={isActive ? "chip-active" : "chip-idle"}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {cat.name}
          </button>
        );
      })}
    </div>
  );
}
