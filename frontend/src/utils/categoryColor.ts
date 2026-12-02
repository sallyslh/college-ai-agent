export interface CategoryColor {
  pastel: string;
  ink: string;
}

// Same pastel-bg/saturated-ink formula as the original design, mapped onto
// the college's real category names (Administrative, Beauty, Car
// Electronics, Computer/IT, Cooking, Design, Fashion, Health & Sports,
// Jewelry, Languages, Others, Photography). A deterministic visual system,
// not fabricated data -- same category always gets the same color.
const CATEGORY_COLORS: Record<string, CategoryColor> = {
  "Computer/IT": { pastel: "#DCE7FF", ink: "#3355E8" },
  Design: { pastel: "#FCE1EE", ink: "#D63384" },
  Beauty: { pastel: "#ECE3FF", ink: "#7C3AED" },
  Fashion: { pastel: "#F3E8FF", ink: "#9333EA" },
  Photography: { pastel: "#FFE9CF", ink: "#C2670A" },
  Administrative: { pastel: "#DEF5E9", ink: "#0F9D58" },
  Cooking: { pastel: "#FBE1D6", ink: "#C2410C" },
  Languages: { pastel: "#D9F2EF", ink: "#0E8F87" },
  "Car Electronics": { pastel: "#E3EEF2", ink: "#1D6E8C" },
  "Health & Sports": { pastel: "#FCE4E4", ink: "#DC2626" },
  Jewelry: { pastel: "#FBEFD9", ink: "#B7791F" },
  Others: { pastel: "#EDEDF2", ink: "#5624D0" },
};

const FALLBACK: CategoryColor = { pastel: "#EDEDF2", ink: "#5624D0" };

export function categoryColor(category: string): CategoryColor {
  return CATEGORY_COLORS[category] ?? FALLBACK;
}
