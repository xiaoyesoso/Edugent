import { useEffect, useRef } from "react";
import { render as katexRender } from "katex";
import "katex/dist/katex.min.css";

interface MathFormulaProps {
  text: string;
  block?: boolean;
}

export function MathFormula({ text, block = false }: MathFormulaProps) {
  const ref = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (ref.current) {
      katexRender(text, ref.current, {
        throwOnError: false,
        displayMode: block,
      });
    }
  }, [text, block]);

  return <span ref={ref} />;
}
