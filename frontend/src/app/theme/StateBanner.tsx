import React from "react";

interface StateBannerProps {
  variant: "loading" | "empty";
  title: string;
  description?: string;
}

export const StateBanner: React.FC<StateBannerProps> = ({ variant, title, description }) => {
  return (
    <div
      data-testid={`state-banner-${variant}`}
      className="w-full bg-white border border-[#E5E5EA] rounded-[24px] sm:rounded-[28px] p-5 sm:p-7 text-sm text-[#6E6E73] shadow-[0_12px_34px_rgba(0,0,0,0.04)] leading-relaxed"
    >
      <div className="flex items-center gap-3 mb-2">
        {variant === "loading" ? (
          <span className="w-3 h-3 rounded-full bg-[#0071E3] animate-pulse shrink-0" />
        ) : (
          <span className="w-3 h-3 rounded-full bg-[#D2D2D7] shrink-0" />
        )}
        <p className="font-semibold text-[#1D1D1F] text-base">{title}</p>
      </div>
      {variant === "loading" && (
        <div className="space-y-2 mt-3" aria-hidden="true">
          <div className="h-3 bg-[#F5F5F7] rounded-full w-3/4 animate-pulse" />
          <div className="h-3 bg-[#F5F5F7] rounded-full w-1/2 animate-pulse" />
        </div>
      )}
      {description && <p className="text-sm text-[#6E6E73] mt-1">{description}</p>}
    </div>
  );
};
