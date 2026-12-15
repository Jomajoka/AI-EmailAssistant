"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { login } from "@/lib/api";
import { loginMessage } from "@/lib/loginMessages";
import { motion } from "framer-motion";

function LoginNotice() {
  const message = loginMessage(useSearchParams());
  if (!message) return null;
  return (
    <p role="alert" className="w-full text-sm text-red-700 bg-red-50 border border-red-100 rounded-lg px-3 py-2 text-center">
      {message}
    </p>
  );
}

export default function LoginPage() {
  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-6">

      <motion.div
        initial={{ opacity: 0, y: 40, scale: 0.95 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.5, ease: "easeOut" }}
        className="bg-white rounded-xl border border-gray-200 p-10 flex flex-col items-center gap-6 w-full max-w-sm shadow-lg"
      >
        
        {/* Icon */}
        <motion.div
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ delay: 0.2, duration: 0.4 }}
          className="w-12 h-12 rounded-xl bg-gray-800 flex items-center justify-center"
        >
          <svg
            viewBox="0 0 24 24"
            className="w-6 h-6 text-white fill-none stroke-current stroke-2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
            <polyline points="22,6 12,13 2,6"/>
          </svg>
        </motion.div>

        {/* Text */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="text-center"
        >
          <h1 className="text-lg font-semibold text-gray-800">
            AI EmailAssist
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Sign in to manage your emails, meetings, and tasks
          </p>
        </motion.div>

        {/* useSearchParams needs a Suspense boundary for static rendering */}
        <Suspense fallback={null}>
          <LoginNotice />
        </Suspense>

        {/* Google login button */}
        <motion.button
          onClick={login}
          whileHover={{ scale: 1.03 }}
          whileTap={{ scale: 0.97 }}
          transition={{ type: "spring", stiffness: 300 }}
          className="w-full flex items-center justify-center gap-3 px-4 py-2.5 rounded-lg border border-gray-200 hover:bg-gray-50 text-sm font-medium text-gray-700"
        >
          {/* Google icon */}
          <svg viewBox="0 0 24 24" className="w-4 h-4">
            <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/>
            <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
            <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z" fill="#FBBC05"/>
            <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
          </svg>
          Continue with Google
        </motion.button>

        {/* Footer */}
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
          className="text-xs text-gray-500 text-center"
        >
          By signing in you agree to allow EmailAssist to read and process your emails.
        </motion.p>

      </motion.div>
    </div>
  );
}