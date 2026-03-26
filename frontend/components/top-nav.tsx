"use client";

import Link from "next/link";
import Image from "next/image";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const navItems = [
  { href: "/review", label: "검토 결과" },
  { href: "/upload", label: "계약서 업로드" },
  { href: "/settings", label: "AI 학습 설정" },
];

export function TopNav() {
  const pathname = usePathname();

  return (
    <header className="h-14 border-b border-border bg-white shrink-0 flex items-center px-6 gap-12">
      {/* Logo */}
      <Link href="/review" className="flex items-center gap-5 shrink-0 border-r border-border pr-10 mr-2">
        <Image
          src="/logo.png"
          alt="KRAFTON"
          width={80}
          height={24}
          className="object-contain"
        />
        <div className="flex flex-col">
          <span className="text-[15px] font-semibold text-foreground tracking-tight leading-tight">
            Tax Reviewer
          </span>
          <span className="text-[10px] text-muted-foreground leading-tight">
            계약서 검토 Agent
          </span>
        </div>
      </Link>

      {/* Navigation */}
      <nav className="flex items-center gap-1 h-full">
        {navItems.map((item) => {
          const isActive =
            pathname === item.href || pathname.startsWith(item.href + "/");
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "relative h-full flex items-center px-4 text-[13px] font-medium transition-colors",
                isActive
                  ? "text-primary"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              {item.label}
              {isActive && (
                <span className="absolute bottom-0 left-0 right-0 h-[2px] bg-primary" />
              )}
            </Link>
          );
        })}
      </nav>

      {/* Right side */}
      <div className="ml-auto flex items-center gap-4">
        <span className="text-[13px] text-muted-foreground italic">
          Developed by AX Node
        </span>
      </div>
    </header>
  );
}
