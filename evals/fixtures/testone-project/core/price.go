// Package core prices parcels.
package core

// Cost returns the price in cents of a parcel of the given weight in grams.
func Cost(grams int) int {
	if grams > 1000 {
		return 500
	}
	return 200
}
