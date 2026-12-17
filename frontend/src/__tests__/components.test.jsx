import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { Badge, Button, ConfirmDialog, SeverityBadge } from "@/components/ui/Primitives";

describe("DiffSentry UI Primitives", () => {
  it("renders SeverityBadge with uppercase level", () => {
    render(<SeverityBadge severity="critical" />);
    expect(screen.getByText("CRITICAL")).toBeInTheDocument();
  });

  it("renders Badge and handles Button click", () => {
    const onClick = jest.fn();
    render(
      <div>
        <Badge tone="success">Gate Passed</Badge>
        <Button onClick={onClick}>Run AI Review</Button>
      </div>
    );
    expect(screen.getByText("Gate Passed")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Run AI Review"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("opens and confirms ConfirmDialog", () => {
    const onConfirm = jest.fn();
    const onCancel = jest.fn();
    render(
      <ConfirmDialog
        open={true}
        title="Disconnect Repository"
        description="Confirm disconnect"
        confirmLabel="Disconnect"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    );
    expect(screen.getByText("Disconnect Repository")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Disconnect"));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});
