package rates

import "testing"

func TestRateSingle(t *testing.T) {
	if got := Rate(200); got != 200 {
		t.Fatalf("Rate(200) = %d, want 200", got)
	}
}

func TestRateBulk(t *testing.T) {
	if got := Rate(2000); got != 500 {
		t.Fatalf("Rate(2000) = %d, want 500", got)
	}
}
