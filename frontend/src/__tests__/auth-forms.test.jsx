import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import LoginPage from "@/app/login/page";
import RegisterPage from "@/app/register/page";
import { AuthProvider } from "@/contexts/AuthContext";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  usePathname: () => "/login",
}));

describe("Authentication Pages", () => {
  it("validates required fields on Login form", async () => {
    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    );
    const submitBtn = screen.getAllByRole("button", { name: /sign in/i }).find((b) => b.type === "submit");
    fireEvent.submit(submitBtn.closest("form"));
    await waitFor(() => {
      expect(screen.getByText("Email is required")).toBeInTheDocument();
      expect(screen.getByText("Password is required")).toBeInTheDocument();
    });
  });

  it("validates minimum password length on Register form", async () => {
    render(
      <AuthProvider>
        <RegisterPage />
      </AuthProvider>
    );
    fireEvent.change(screen.getByPlaceholderText("Ajay Kumar"), { target: { value: "Ajay" } });
    fireEvent.change(screen.getByPlaceholderText("ajay@company.com"), { target: { value: "ajay@diffsentry.dev" } });
    fireEvent.change(screen.getByPlaceholderText("At least 8 characters"), { target: { value: "short" } });
    fireEvent.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByText("Password must be at least 8 characters")).toBeInTheDocument();
    });
  });
});
