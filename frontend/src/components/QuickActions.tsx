interface QuickActionsProps {
  onSelect: (prompt: string) => void;
}

const PROMPTS = [
  "How much does the Cyber Security course cost?",
  "Which course would you recommend for me?",
  "Do you have a branch near me?",
  "How do I apply?",
];

export default function QuickActions({ onSelect }: QuickActionsProps) {
  return (
    <div className="quick-actions">
      {PROMPTS.map((prompt) => (
        <button key={prompt} type="button" className="quick-action" onClick={() => onSelect(prompt)}>
          {prompt}
        </button>
      ))}
    </div>
  );
}
