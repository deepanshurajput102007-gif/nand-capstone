// Part C - Box.asm (Personal number K = 34)
// Draws a black box while any key is pressed; clears it when released.
//
// Box parameters for K = 34:
//   Start row   = K = 34  -> start address = SCREEN (16384) + 32 * 34 = 17472
//   Height      = 20 rows (rows 34 to 53)
//   Width       = 16 * ((K mod 4) + 1) = 16 * ((34 mod 4) + 1) = 16 * 3 = 48 pixels (3 words)

(LOOP)
    // Check keyboard memory map (RAM[24576])
    @KBD
    D=M
    @SET_BLACK
    D;JNE           // If any key is pressed (KBD != 0), draw black (-1)

    @color
    M=0             // No key pressed: color = 0 (white / clear)
    @DRAW_START
    0;JMP

(SET_BLACK)
    @color
    M=-1            // Key pressed: color = -1 (0xFFFF, 16 black pixels)

(DRAW_START)
    // Start at row 34: SCREEN + 32 * 34 = 16384 + 1088 = 17472
    @17472
    D=A
    @rowAddr
    M=D

    // Box height = 20 rows
    @20
    D=A
    @rowCount
    M=D

(ROW_LOOP)
    @rowCount
    D=M
    @LOOP
    D;JEQ           // Done drawing all 20 rows; re-check keyboard

    // ptr = rowAddr (first word of current row, at the left edge)
    @rowAddr
    D=M
    @ptr
    M=D

    // Box width = 3 words (48 pixels)
    @3
    D=A
    @colCount
    M=D

(COL_LOOP)
    @colCount
    D=M
    @NEXT_ROW
    D;JEQ           // Finished all 3 words in this row

    // Write color to screen word at *ptr
    @color
    D=M
    @ptr
    A=M
    M=D

    // Advance to next word in the row
    @ptr
    M=M+1
    @colCount
    M=M-1

    @COL_LOOP
    0;JMP

(NEXT_ROW)
    // Advance rowAddr by 32 words (1 screen row)
    @32
    D=A
    @rowAddr
    M=D+M

    // Decrement remaining rows
    @rowCount
    M=M-1

    @ROW_LOOP
    0;JMP
