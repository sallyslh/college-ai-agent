import { motion, useReducedMotion } from "framer-motion";
import type { ReactNode } from "react";

interface PageMotionProps {
  children: ReactNode;
  /** The /chat route needs to fill the remaining viewport height and
   * scroll internally (see .chat-page in index.css) -- everything else
   * is normal scrolling page content. */
  fill?: boolean;
}

export default function PageMotion({ children, fill = false }: PageMotionProps) {
  const reduceMotion = useReducedMotion();
  const variants = reduceMotion
    ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 } }
    : { initial: { opacity: 0, y: 18 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -12 } };

  return (
    <motion.div
      variants={variants}
      initial="initial"
      animate="animate"
      exit="exit"
      transition={{ duration: reduceMotion ? 0.15 : 0.32, ease: [0.22, 1, 0.36, 1] }}
      style={fill ? { display: "flex", flexDirection: "column", flex: 1, minHeight: 0 } : undefined}
    >
      {children}
    </motion.div>
  );
}
