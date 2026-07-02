

# LFS Camera Plugin

Allows to select / deselect cameras for training.

- random: select a % of random cameras
- every N camera: select very N camera in the dataset
- distinct: only select cameras that are distinct enough - cameras covering the same as other cameras will be selected
-- use this to deselect cameras that are very near to eachother
- crop box visiblity: create a crop box in the dataset and use this to select only cameras tha cover the crop box. Allows for setting a minimum % of cover before selecting
- enable selection: select cameras in the viewport and enable them
- disable selection: select cameras in the viewport and disable them
- enable all: enable all cameras
- deselect all: disable all cameras
- inverse selection: invert the enable/disable

Option: Hide disabled cameras: when a camera is disabled, it is also hidden in the viewport

<img width="528" height="744" alt="image" src="https://github.com/user-attachments/assets/c7bcd5d9-0cce-4b20-af7b-e24799b9deb5" />


Next:
- export/import camera selection
