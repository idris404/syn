import * as React from "react";

import { cn } from "@/lib/utils";

const Input = React.forwardRef<HTMLInputElement, React.ComponentProps<"input">>(
  ({ className, ...props }, ref) => {
    return (
      <input
        className={cn(
          "h-11 w-full rounded-lg border border-[var(--syn-border)] bg-white px-3 py-2 text-sm text-[var(--syn-text)] placeholder:text-[var(--syn-muted)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--syn-accent)]",
          className
        )}
        ref={ref}
        {...props}
      />
    );
  }
);
Input.displayName = "Input";

export { Input };
