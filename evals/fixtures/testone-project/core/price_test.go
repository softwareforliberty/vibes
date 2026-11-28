package core

import "testing"

func TestCostLight(t *testing.T) {
	if got := Cost(200); got != 200 {
		t.Fatalf("Cost(200) = %d, want 200", got)
	}
}

func TestCostHeavy(t *testing.T) {
	if got := Cost(2000); got != 500 {
		t.Fatalf("Cost(2000) = %d, want 500", got)
	}
}
