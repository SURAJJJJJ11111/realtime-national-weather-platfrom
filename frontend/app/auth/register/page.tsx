"use client";

import Link from "next/link";
import { CloudRain } from "lucide-react";

export default function RegisterPage() {
  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center px-4">
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-8 max-w-sm w-full">
        <div className="flex items-center gap-3 mb-8">
          <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
            <CloudRain className="w-5 h-5 text-white" />
          </div>
          <span className="font-semibold text-white text-sm">NWIP</span>
        </div>
        <h1 className="text-xl font-bold text-white mb-1">Create Account</h1>
        <p className="text-slate-400 text-sm mb-6">
          Full registration will be available in Phase 2
        </p>
        <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-4 text-xs text-slate-400 mb-6">
          Phase 2 will implement JWT-based registration with role assignment
          (citizen / moderator / administrator).
        </div>
        <p className="text-slate-500 text-xs text-center">
          Already have an account?{" "}
          <Link href="/auth/login" className="text-blue-400 hover:underline">
            Sign In
          </Link>
        </p>
      </div>
    </div>
  );
}

