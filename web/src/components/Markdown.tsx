import type { ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { MathFormula } from "./MathFormula";

interface MarkdownProps {
  text: string;
  className?: string;
}

type Segment =
  | { type: "text"; content: string }
  | { type: "math"; content: string; block: boolean };

/**
 * 把文本拆分为普通文本段与 LaTeX 公式段。
 * 公式直接渲染，文本再交给 ReactMarkdown。
 */
function splitText(text: string): Segment[] {
  const segments: Segment[] = [];
  // 先处理块级公式，临时占位避免被行内正则干扰
  const blockPlaceholders: string[] = [];
  let withBlocks = text.replace(/\$\$([\s\S]*?)\$\$/g, (_, math) => {
    const index = blockPlaceholders.length;
    blockPlaceholders.push(math.trim());
    return `\u0000BLOCK${index}\u0000`;
  });

  // 再处理行内公式
  const inlinePlaceholders: string[] = [];
  withBlocks = withBlocks.replace(/(?<!\$)\$(?!\$)([^\s$][^$]*?)\$(?!\$)/g, (_, math) => {
    const index = inlinePlaceholders.length;
    inlinePlaceholders.push(math.trim());
    return `\u0000INLINE${index}\u0000`;
  });

  // 按占位符切分
  const parts = withBlocks.split(/\u0000(BLOCK\d+|INLINE\d+)\u0000/);
  for (const part of parts) {
    if (!part) continue;
    if (part.startsWith("BLOCK")) {
      const index = Number(part.slice(5));
      segments.push({ type: "math", content: blockPlaceholders[index], block: true });
    } else if (part.startsWith("INLINE")) {
      const index = Number(part.slice(6));
      segments.push({ type: "math", content: inlinePlaceholders[index], block: false });
    } else {
      segments.push({ type: "text", content: part });
    }
  }
  return segments;
}

export function Markdown({ text, className = "" }: MarkdownProps) {
  const segments = splitText(text);

  return (
    <div className={`prose prose-sm max-w-none ${className}`}>
      {segments.map((seg, i) =>
        seg.type === "math" ? (
          seg.block ? (
            <div key={i} className="my-3 overflow-x-auto">
              <MathFormula text={seg.content} block />
            </div>
          ) : (
            <span key={i} className="mx-0.5 inline-block align-middle">
              <MathFormula text={seg.content} />
            </span>
          )
        ) : (
          <ReactMarkdown
            key={i}
            remarkPlugins={[remarkGfm]}
            components={markdownComponents}
          >
            {seg.content}
          </ReactMarkdown>
        ),
      )}
    </div>
  );
}

const markdownComponents: Record<string, React.FC<any>> = {
  p: ({ children }) => <p className="my-1.5 leading-relaxed">{children}</p>,
  strong: ({ children }) => <strong className="font-semibold text-gray-900">{children}</strong>,
  em: ({ children }) => <em className="italic text-gray-800">{children}</em>,
  ul: ({ children }) => <ul className="my-1.5 list-disc space-y-0.5 pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="my-1.5 list-decimal space-y-0.5 pl-5">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
  code: ({ children }) => {
    const content = reactNodeToString(children);
    return (
      <code className="rounded bg-gray-100 px-1 py-0.5 text-xs font-mono text-rose-600">
        {content}
      </code>
    );
  },
  pre: ({ children }) => (
    <pre className="my-2 overflow-x-auto rounded-lg bg-gray-900 p-3 text-xs text-gray-100">
      {children}
    </pre>
  ),
  a: ({ href, children }: { href?: string; children?: ReactNode }) => (
    <a href={href} className="text-indigo-600 hover:underline" target="_blank" rel="noreferrer">
      {children}
    </a>
  ),
  blockquote: ({ children }) => (
    <blockquote className="my-2 border-l-4 border-indigo-200 pl-3 italic text-gray-600">
      {children}
    </blockquote>
  ),
  img: ({ src, alt }: { src?: string; alt?: string }) => {
    // 避免空 src 触发 React warning；图片在对话场景极少使用
    if (!src) return null;
    return <img src={src} alt={alt} className="my-2 rounded-lg" />;
  },
};

function reactNodeToString(node: ReactNode): string {
  if (node === null || node === undefined) return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(reactNodeToString).join("");
  return "";
}
