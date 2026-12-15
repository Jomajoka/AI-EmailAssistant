export const priorityColors: Record<string, string> = {
  High: "bg-red-100 text-red-700",
  Medium: "bg-yellow-100 text-yellow-700",
  Low: "bg-green-100 text-green-700",
};

// One entry per category in ALLOWED_CATEGORIES (app/services/agent_service.py).
export const categoryColors: Record<string, string> = {
  Work: "bg-blue-100 text-blue-700",
  Personal: "bg-purple-100 text-purple-700",
  Finance: "bg-orange-100 text-orange-700",
  Travel: "bg-teal-100 text-teal-700",
  Social: "bg-pink-100 text-pink-700",
  Promotional: "bg-amber-50 text-amber-700",
  Other: "bg-gray-100 text-gray-600",
  Unknown: "bg-gray-100 text-gray-600",
};
