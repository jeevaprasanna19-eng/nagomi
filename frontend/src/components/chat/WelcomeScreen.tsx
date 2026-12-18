import { BookOpen, Code2, FileText, Lightbulb } from 'lucide-react'
import { NagomiLogo } from '@/components/ui/nagomi-logo'

interface WelcomeScreenProps {
  onSelectPrompt: (prompt: string) => void
}

const EXAMPLE_PROMPTS = [
  {
    title: 'Explain a complex topic.',
    prompt: 'Explain how transformer attention mechanisms work, using a clear intuition and a concise example.',
    icon: BookOpen,
  },
  {
    title: 'Help me write Python code.',
    prompt: 'Write a clean, type-annotated Python async retry decorator with exponential backoff and unit tests.',
    icon: Code2,
  },
  {
    title: 'Summarize a document.',
    prompt: 'I want to summarize a document. Tell me the key insights and action items once I attach it.',
    icon: FileText,
  },
  {
    title: 'Help me brainstorm an idea.',
    prompt: 'Help me brainstorm three practical product architecture ideas for a personal knowledge assistant.',
    icon: Lightbulb,
  },
]

export function WelcomeScreen({ onSelectPrompt }: WelcomeScreenProps) {
  return (
    <div className="mx-auto flex max-w-3xl flex-col items-center justify-center px-4 py-10 text-center sm:py-16">
      <NagomiLogo size="lg" className="mb-5" />
      <h2 className="text-2xl font-semibold tracking-tight text-[#30251F] sm:text-3xl">
        Welcome to NAGOMI
      </h2>
      <p className="mt-2 max-w-md text-sm text-[#593A2B] sm:text-base">
        Your conversations, remembered with intelligence.
      </p>

      <div className="mt-8 grid w-full grid-cols-1 gap-3 text-left sm:grid-cols-2">
        {EXAMPLE_PROMPTS.map((item) => {
          const Icon = item.icon
          return (
            <button
              key={item.title}
              type="button"
              onClick={() => onSelectPrompt(item.prompt)}
              className="group flex items-start gap-3 rounded-2xl border border-[#593A2B]/15 bg-[#FFFCF7] p-4 text-left shadow-soft transition-all hover:border-[#722F37]/45 hover:shadow-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#722F37]"
            >
              <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#F5EBDD] text-[#722F37] transition-colors group-hover:bg-[#722F37] group-hover:text-[#FFFCF7]">
                <Icon className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-[#30251F]">{item.title}</p>
                <p className="mt-1 line-clamp-2 text-xs text-[#30251F]/65">{item.prompt}</p>
              </div>
            </button>
          )
        })}
      </div>
    </div>
  )
}
