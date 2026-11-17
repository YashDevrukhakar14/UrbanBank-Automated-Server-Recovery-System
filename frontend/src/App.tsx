import { BrowserRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { AuthProvider } from "@/lib/auth";
import { createQueryClient } from "@/lib/queryClient";
import { ThemeProvider } from "@/lib/theme";
import { TooltipProvider } from "@/components/ui/overlay";
import { AppRoutes } from "@/routes";

const queryClient = createQueryClient();

export default function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <TooltipProvider>
            <BrowserRouter>
              <AppRoutes />
            </BrowserRouter>
            <Toaster
              position="bottom-right"
              toastOptions={{
                className: "!rounded-md !border !border-line !bg-surface !text-ink !shadow-pop !text-sm",
              }}
            />
          </TooltipProvider>
        </AuthProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
